import json
import unittest
from types import SimpleNamespace
from urllib.error import URLError
from unittest.mock import AsyncMock, Mock, patch

from app.agent.conversation import ConversationManager
from app.mcp.action_manager import ActionManager
from app.services.circuit_breaker import CircuitBreaker


class FakeLLM:

    def __init__(
        self,
        response="Groq response",
        tool_responses=None,
        generate_error=None,
    ):
        self.last_usage = {
            "input_tokens": 1,
            "output_tokens": 1,
            "total_tokens": 2,
        }
        self.last_latency = 0.0
        self.response = response
        self.generate_error = generate_error
        self.tool_responses = list(tool_responses or [])
        self.generate_calls = []
        self.generate_with_tools_calls = []

    def generate(self, messages, **kwargs):
        self.generate_calls.append((messages, kwargs))
        if self.generate_error is not None:
            raise self.generate_error
        return self.response

    def generate_with_tools(self, messages, tools, tool_choice="auto"):
        self.generate_with_tools_calls.append(
            (messages, tools, tool_choice),
        )
        return self.tool_responses.pop(0)


class FakeMCPClient:

    def __init__(self):
        self.get_groq_tools = AsyncMock(return_value=[
            {
                "type": "function",
                "function": {"name": "add_to_cart"},
            },
        ])
        self.get_customer_context = Mock(
            return_value=SimpleNamespace(customer_id="customer"),
        )
        self.is_authenticated = Mock(return_value=True)
        self.call_tool = AsyncMock()


class FakeToolResponse:

    def __init__(self, tool_calls=None, content=""):
        self.tool_calls = tool_calls or []
        self.content = content

    def model_dump(self, exclude_none=True):
        return {
            "role": "assistant",
            "content": self.content,
            "tool_calls": [],
        }


class ConversationMessageRouterTests(unittest.IsolatedAsyncioTestCase):

    def make_manager(
        self,
        classification,
        *,
        keep_turns=5,
        rag_service=None,
        mcp_client=None,
        action_manager=None,
        llm=None,
    ):
        manager = ConversationManager(
            llm=llm or FakeLLM(),
            keep_turns=keep_turns,
            rag_service=rag_service,
            mcp_client=mcp_client,
            action_manager=action_manager,
        )
        manager.message_router = Mock()
        manager.message_router.classify_message.return_value = classification
        return manager

    async def test_confident_social_bypasses_pipeline_and_preserves_history(self):
        llm = FakeLLM()
        rag_service = Mock()
        mcp_client = FakeMCPClient()
        action_manager = ActionManager()
        classification = {
            "category": "social_only",
            "confidence": 0.95,
            "response": "You're welcome!",
        }
        manager = self.make_manager(
            classification,
            keep_turns=1,
            rag_service=rag_service,
            mcp_client=mcp_client,
            action_manager=action_manager,
            llm=llm,
        )
        manager.messages.extend([
            {"role": "user", "content": "Earlier question"},
            {"role": "assistant", "content": "Earlier answer"},
        ])
        original_state = manager.customer_state
        manager.summary = "Existing summary"

        with patch(
            "app.agent.conversation.state.update_customer_state"
        ) as update_state:
            response = await manager.send_message("Thanks!")

        self.assertEqual(response, "You're welcome!")
        self.assertEqual(
            manager.messages[-2:],
            [
                {"role": "user", "content": "Thanks!"},
                {"role": "assistant", "content": "You're welcome!"},
            ],
        )
        self.assertEqual(manager.customer_state, original_state)
        self.assertEqual(manager.summary, "Existing summary")
        self.assertEqual(manager.usage_tracker["requests"], 0)
        self.assertEqual(llm.generate_calls, [])
        self.assertEqual(llm.generate_with_tools_calls, [])
        manager.message_router.classify_message.assert_called_once_with(
            "Thanks!",
            recent_context=[
                {"role": "user", "content": "Earlier question"},
                {"role": "assistant", "content": "Earlier answer"},
            ],
        )
        update_state.assert_not_called()
        rag_service.retrieve_context.assert_not_called()
        mcp_client.get_groq_tools.assert_not_awaited()
        mcp_client.call_tool.assert_not_awaited()

        context = manager.build_context()
        self.assertEqual(
            context[-2:],
            [
                {"role": "user", "content": "Thanks!"},
                {"role": "assistant", "content": "You're welcome!"},
            ],
        )

    async def test_non_social_categories_continue_through_groq_pipeline(self):
        for category in (
            "customer_information",
            "mixed",
            "uncertain",
        ):
            with self.subTest(category=category):
                llm = FakeLLM()
                rag_service = Mock()
                classification = {
                    "category": category,
                    "confidence": 0.95,
                    "response": None,
                    "state_update_required": category != "uncertain",
                }
                manager = self.make_manager(
                    classification,
                    rag_service=rag_service,
                    llm=llm,
                )

                with patch(
                    "app.agent.conversation.state.update_customer_state",
                    return_value=manager.customer_state,
                ) as update_state:
                    response = await manager.send_message("A store question")

                self.assertEqual(response, "Groq response")
                self.assertEqual(len(llm.generate_calls), 1)
                self.assertEqual(
                    manager.messages[-2:],
                    [
                        {"role": "user", "content": "A store question"},
                        {"role": "assistant", "content": "Groq response"},
                    ],
                )
                if category == "uncertain":
                    update_state.assert_not_called()
                else:
                    update_state.assert_called_once()
                rag_service.retrieve_context.assert_called_once_with(
                    "A store question",
                )

    async def test_product_discovery_skips_rag_and_selects_catalog_tools(self):
        rag_service = Mock()
        mcp_client = FakeMCPClient()
        mcp_client.get_groq_tools.return_value = []
        manager = self.make_manager(
            {
                "category": "customer_information",
                "confidence": 0.95,
                "response": None,
                "state_update_required": False,
            },
            rag_service=rag_service,
            mcp_client=mcp_client,
        )

        response = await manager.send_message(
            "Can you suggest me a trimmer?"
        )

        self.assertEqual(response, "Groq response")
        rag_service.retrieve_context.assert_not_called()
        mcp_client.get_groq_tools.assert_awaited_once_with(
            tool_names={"list_products", "get_product"},
        )

    def test_tool_selection_uses_context_and_falls_back_when_uncertain(self):
        classification = {"category": "action_request"}

        self.assertEqual(
            ConversationManager._select_mcp_tool_names(
                "Create a new wishlist",
                classification,
                [],
            ),
            {"list_wishlists", "get_wishlist", "create_wishlist"},
        )
        self.assertEqual(
            ConversationManager._select_mcp_tool_names(
                "Add the espresso machine to my wishlist",
                classification,
                [],
            ),
            {
                "list_wishlists",
                "get_wishlist",
                "add_wishlist_item",
                "list_products",
                "get_product",
            },
        )
        self.assertEqual(
            ConversationManager._select_mcp_tool_names(
                "Remove the beard trimmer from my wishlist",
                classification,
                [],
            ),
            {"remove_wishlist_item"},
        )
        self.assertEqual(
            ConversationManager._select_mcp_tool_names(
                "Remove the kettle from my wishlist",
                {"category": "uncertain"},
                [],
            ),
            {"remove_wishlist_item"},
        )
        self.assertEqual(
            ConversationManager._select_mcp_tool_names(
                "Don't remove the kettle from my wishlist",
                {"category": "action_request"},
                [],
            ),
            set(),
        )
        self.assertEqual(
            ConversationManager._select_mcp_tool_names(
                "Yes, add it",
                classification,
                [{"role": "assistant", "content": "Add it to your cart?"}],
            ),
            {"get_active_cart", "add_to_cart"},
        )

    async def test_wishlist_removal_resolves_item_before_confirmation(self):
        tool_call = SimpleNamespace(
            id="remove-call",
            function=SimpleNamespace(
                name="remove_wishlist_item",
                arguments=json.dumps({"product_name": "beard trimmer"}),
            ),
        )
        llm = FakeLLM(tool_responses=[
            FakeToolResponse(tool_calls=[tool_call]),
            FakeToolResponse(content="Please confirm removing it."),
        ])
        mcp_client = FakeMCPClient()
        resolved_arguments = {
            "product_name": "Cordless Beard Trimmer",
            "wishlist_name": "My Wishlist",
            "wishlist_id": "wish_1",
            "item_id": "item_1",
        }
        lookup_result = SimpleNamespace(
            is_error=False,
            structured_content={"matches": [resolved_arguments]},
        )
        remove_result = SimpleNamespace(
            is_error=False,
            structured_content={
                "message": "Removed Cordless Beard Trimmer from My Wishlist.",
            },
        )
        mcp_client.call_tool.side_effect = [lookup_result, remove_result]
        action_manager = ActionManager()
        manager = self.make_manager(
            {"category": "action_request"},
            action_manager=action_manager,
            llm=llm,
            mcp_client=mcp_client,
        )

        response = await manager._generate_with_mcp(
            [{"role": "system", "content": "System prompt"}],
            tool_names={"remove_wishlist_item"},
        )

        self.assertEqual(response, "Please confirm removing it.")
        self.assertEqual(
            llm.generate_with_tools_calls[0][2],
            "required",
        )
        self.assertEqual(
            llm.generate_with_tools_calls[1][2],
            "none",
        )
        self.assertEqual(len(manager.pending_actions), 1)
        pending = manager.pending_actions[0]
        self.assertEqual(
            pending["description"],
            "Remove Cordless Beard Trimmer from My Wishlist.",
        )
        self.assertEqual(
            pending["arguments"],
            resolved_arguments,
        )
        self.assertEqual(
            mcp_client.call_tool.await_args_list[0].args,
            (
                "find_wishlist_item",
                {"product_name": "beard trimmer"},
            ),
        )

        action_manager.confirm_action(pending["action_id"], "customer")
        await action_manager.execute_confirmed_action(
            pending["action_id"],
            "customer",
            mcp_client,
        )

        self.assertEqual(
            mcp_client.call_tool.await_args_list[1].args,
            ("remove_wishlist_item", resolved_arguments),
        )
        self.assertTrue(
            mcp_client.call_tool.await_args_list[1].kwargs["approved"],
        )

    async def test_ambiguous_wishlist_item_does_not_create_pending_removal(self):
        tool_call = SimpleNamespace(
            id="remove-call",
            function=SimpleNamespace(
                name="remove_wishlist_item",
                arguments=json.dumps({"product_name": "beard trimmer"}),
            ),
        )
        llm = FakeLLM(tool_responses=[
            FakeToolResponse(tool_calls=[tool_call]),
            FakeToolResponse(content="Which wishlist should I use?"),
        ])
        mcp_client = FakeMCPClient()
        mcp_client.call_tool.return_value = SimpleNamespace(
            is_error=False,
            structured_content={
                "matches": [
                    {
                        "wishlist_id": "wish_1",
                        "wishlist_name": "My Wishlist",
                        "item_id": "item_1",
                        "product_name": "Beard Trimmer",
                    },
                    {
                        "wishlist_id": "wish_2",
                        "wishlist_name": "Gift Ideas",
                        "item_id": "item_2",
                        "product_name": "Beard Trimmer",
                    },
                ],
            },
        )
        manager = self.make_manager(
            {"category": "action_request"},
            action_manager=ActionManager(),
            llm=llm,
            mcp_client=mcp_client,
        )

        response = await manager._generate_with_mcp(
            [{"role": "system", "content": "System prompt"}],
            tool_names={"remove_wishlist_item"},
        )

        self.assertEqual(response, "Which wishlist should I use?")
        self.assertEqual(manager.pending_actions, [])
        mcp_client.call_tool.assert_awaited_once_with(
            "find_wishlist_item",
            {"product_name": "beard trimmer"},
        )
        self.assertIsNone(
            ConversationManager._select_mcp_tool_names(
                "Show me options",
                {"category": "uncertain"},
                [],
            )
        )

    async def test_wishlist_errors_are_sanitized_and_not_misreported_as_missing_ids(self):
        cases = [
            (
                "Customer authentication failed for the wishlist request (HTTP 401).",
                "sign in again",
            ),
            (
                "Wishlist API request failed (HTTP 500); private backend details.",
                "store API error",
            ),
        ]

        for error, expected_guidance in cases:
            with self.subTest(error=error):
                llm = FakeLLM(tool_responses=[
                    FakeToolResponse(tool_calls=[
                        SimpleNamespace(
                            id="wishlist-call",
                            function=SimpleNamespace(
                                name="list_wishlists",
                                arguments="{}",
                            ),
                        ),
                    ]),
                    FakeToolResponse(content="Wishlist request failed."),
                ])
                mcp_client = FakeMCPClient()
                mcp_client.get_groq_tools.return_value = [
                    {"type": "function", "function": {"name": "list_wishlists"}},
                ]
                mcp_client.call_tool.return_value = SimpleNamespace(
                    isError=False,
                    structuredContent={"error": error},
                )
                manager = ConversationManager(
                    llm=llm,
                    mcp_client=mcp_client,
                )

                await manager._generate_with_mcp(
                    [{"role": "system", "content": "System prompt"}],
                    tool_names={"list_wishlists"},
                )

                groq_messages = llm.generate_with_tools_calls[1][0]
                tool_message = next(
                    message
                    for message in groq_messages
                    if message["role"] == "tool"
                )
                error_instruction = next(
                    message["content"]
                    for message in groq_messages
                    if (
                        message["role"] == "system"
                        and "Wishlist retrieval failed" in message["content"]
                    )
                )
                self.assertNotIn("private backend details", tool_message["content"])
                self.assertIn("wishlist ID or name", error_instruction)
                self.assertIn(expected_guidance, error_instruction)
                self.assertEqual(len(llm.generate_with_tools_calls), 2)
                self.assertEqual(len(llm.generate_calls), 0)

    async def test_failed_generation_rolls_back_current_user_message(self):
        llm = FakeLLM(generate_error=RuntimeError("provider unavailable"))
        manager = self.make_manager(
            {
                "category": "customer_information",
                "confidence": 0.95,
                "response": None,
            },
            llm=llm,
        )
        manager.messages.extend([
            {"role": "user", "content": "Earlier question"},
            {"role": "assistant", "content": "Earlier answer"},
        ])

        with patch(
            "app.agent.conversation.state.update_customer_state",
            return_value=manager.customer_state,
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "provider unavailable",
            ):
                await manager.send_message("Failed request")

        self.assertEqual(
            manager.messages[-2:],
            [
                {"role": "user", "content": "Earlier question"},
                {"role": "assistant", "content": "Earlier answer"},
            ],
        )

    async def test_action_request_uses_existing_approval_workflow(self):
        tool_call = SimpleNamespace(
            id="call-add",
            function=SimpleNamespace(
                name="add_to_cart",
                arguments=json.dumps({
                    "quantity": 1,
                    "variant_id": "variant",
                    "cart_id": "cart",
                }),
            ),
        )
        llm = FakeLLM(tool_responses=[
            FakeToolResponse(tool_calls=[tool_call]),
            FakeToolResponse(content="Please confirm the cart change."),
        ])
        mcp_client = FakeMCPClient()
        action_manager = ActionManager()
        manager = self.make_manager(
            {
                "category": "action_request",
                "confidence": 0.95,
                "response": None,
            },
            mcp_client=mcp_client,
            action_manager=action_manager,
            llm=llm,
        )

        with patch(
            "app.agent.conversation.state.update_customer_state",
            return_value=manager.customer_state,
        ):
            response = await manager.send_message("Add this to my cart")

        self.assertEqual(response, "Please confirm the cart change.")
        self.assertEqual(len(llm.generate_with_tools_calls), 2)
        self.assertEqual(len(manager.pending_actions), 1)
        pending = manager.pending_actions[0]
        self.assertEqual(pending["status"], "pending")
        self.assertEqual(pending["action_type"], "add_to_cart")
        mcp_client.call_tool.assert_not_awaited()

    async def test_low_confidence_social_does_not_bypass_groq(self):
        llm = FakeLLM()
        manager = self.make_manager(
            {
                "category": "social_only",
                "confidence": 0.84,
                "response": "You're welcome!",
            },
            llm=llm,
        )

        with patch(
            "app.agent.conversation.state.update_customer_state",
            return_value=manager.customer_state,
        ):
            response = await manager.send_message("Thanks!")

        self.assertEqual(response, "Groq response")
        self.assertEqual(len(llm.generate_calls), 1)

    async def test_router_timeout_falls_back_to_groq_without_duplicate_history(self):
        llm = FakeLLM()
        manager = self.make_manager(
            None,
            llm=llm,
        )
        manager.message_router.classify_message.side_effect = TimeoutError(
            "Ollama timed out",
        )

        with self.assertLogs(
            "app.agent.conversation",
            level="ERROR",
        ):
            with patch(
                "app.agent.conversation.state.update_customer_state",
                return_value=manager.customer_state,
            ):
                response = await manager.send_message("A store question")

        self.assertEqual(response, "Groq response")
        self.assertEqual(len(llm.generate_calls), 1)
        self.assertEqual(
            manager.messages[-2:],
            [
                {"role": "user", "content": "A store question"},
                {"role": "assistant", "content": "Groq response"},
            ],
        )

    async def test_real_router_timeout_and_unavailable_fall_back_to_groq(self):
        failures = [
            TimeoutError("Ollama timed out"),
            URLError(ConnectionRefusedError("Ollama unavailable")),
        ]

        for failure in failures:
            with self.subTest(failure=type(failure).__name__):
                llm = FakeLLM()
                manager = ConversationManager(llm=llm)

                with patch(
                    "app.services.message_router.urllib.request.urlopen",
                    side_effect=failure,
                ):
                    with patch(
                        "app.agent.conversation.state.update_customer_state",
                        return_value=manager.customer_state,
                    ):
                        response = await manager.send_message(
                            "A store question"
                        )

                self.assertEqual(response, "Groq response")
                self.assertEqual(len(llm.generate_calls), 1)
                self.assertEqual(
                    manager.messages[-2:],
                    [
                        {"role": "user", "content": "A store question"},
                        {"role": "assistant", "content": "Groq response"},
                    ],
                )

    async def test_rag_circuit_skips_repeated_failed_retrievals(self):
        llm = FakeLLM()
        rag_service = Mock()
        rag_service.retrieve_context.side_effect = RuntimeError(
            "RAG backend unavailable",
        )
        manager = self.make_manager(
            {
                "category": "uncertain",
                "confidence": 0.0,
                "response": None,
            },
            rag_service=rag_service,
            llm=llm,
        )
        manager.rag_breaker = CircuitBreaker(failure_threshold=1)

        with patch(
            "app.agent.conversation.state.update_customer_state",
            return_value=manager.customer_state,
        ):
            with self.assertLogs("app.agent.conversation", level="WARNING"):
                first = await manager.send_message("Where is my order?")
                second = await manager.send_message("Where is my order?")

        self.assertEqual(first, "Groq response")
        self.assertEqual(second, "Groq response")
        rag_service.retrieve_context.assert_called_once_with(
            "Where is my order?",
        )
        self.assertEqual(len(llm.generate_calls), 2)

    async def test_identical_repeated_tool_call_is_not_executed_twice(self):
        tool_call = SimpleNamespace(
            id="call-product",
            function=SimpleNamespace(
                name="get_product",
                arguments='{"product_id":"product-1"}',
            ),
        )
        llm = FakeLLM(tool_responses=[
            FakeToolResponse(tool_calls=[tool_call]),
            FakeToolResponse(tool_calls=[tool_call]),
        ])
        mcp_client = FakeMCPClient()
        mcp_client.call_tool.return_value = SimpleNamespace(
            isError=False,
            structuredContent={"name": "Product"},
        )
        manager = self.make_manager(
            {
                "category": "customer_information",
                "confidence": 0.9,
                "response": None,
            },
            mcp_client=mcp_client,
            llm=llm,
        )

        response = await manager._generate_with_mcp([])

        self.assertEqual(response, "Groq response")
        mcp_client.call_tool.assert_awaited_once_with(
            "get_product",
            {"product_id": "product-1"},
        )
        self.assertEqual(len(llm.generate_with_tools_calls), 2)
        self.assertEqual(len(llm.generate_calls), 1)

    async def test_open_mcp_circuit_stops_more_tool_calls_in_the_turn(self):
        first_call = SimpleNamespace(
            id="call-product-1",
            function=SimpleNamespace(
                name="get_product",
                arguments='{"product_id":"product-1"}',
            ),
        )
        second_call = SimpleNamespace(
            id="call-product-2",
            function=SimpleNamespace(
                name="get_product",
                arguments='{"product_id":"product-2"}',
            ),
        )
        llm = FakeLLM(tool_responses=[
            FakeToolResponse(tool_calls=[first_call]),
            FakeToolResponse(tool_calls=[second_call]),
        ])
        mcp_client = FakeMCPClient()
        mcp_client.call_tool.side_effect = RuntimeError(
            "Store API unavailable",
        )
        manager = self.make_manager(
            {
                "category": "customer_information",
                "confidence": 0.9,
                "response": None,
            },
            mcp_client=mcp_client,
            llm=llm,
        )
        manager.mcp_breaker = CircuitBreaker(failure_threshold=1)

        with self.assertLogs("app.agent.conversation", level="WARNING"):
            response = await manager._generate_with_mcp([])

        self.assertEqual(response, "Groq response")
        mcp_client.call_tool.assert_awaited_once_with(
            "get_product",
            {"product_id": "product-1"},
        )
        self.assertEqual(len(llm.generate_with_tools_calls), 1)
        self.assertEqual(len(llm.generate_calls), 1)

    async def test_only_valid_high_confidence_social_result_can_bypass(self):
        invalid_results = [
            {"category": "social_only", "confidence": True, "response": "Hi"},
            {"category": "social_only", "confidence": 1.01, "response": "Hi"},
            {"category": "social_only", "confidence": 0.95, "response": ""},
        ]

        for classification in invalid_results:
            with self.subTest(classification=classification):
                llm = FakeLLM()
                manager = self.make_manager(classification, llm=llm)

                with patch(
                    "app.agent.conversation.state.update_customer_state",
                    return_value=manager.customer_state,
                ):
                    response = await manager.send_message("Thanks!")

                self.assertEqual(response, "Groq response")
                self.assertEqual(len(llm.generate_calls), 1)
