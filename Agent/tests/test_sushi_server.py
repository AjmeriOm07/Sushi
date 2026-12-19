import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from fastapi import HTTPException

from app import sushi_server


class SushiServerTests(unittest.IsolatedAsyncioTestCase):

    async def test_guest_chat_uses_guest_session_without_account_context(self):
        guest_session_id = uuid4()
        conversation_id = uuid4()
        session = SimpleNamespace(
            manager=SimpleNamespace(
                pending_actions=[],
                send_message=AsyncMock(return_value="Here are the details."),
            ),
        )
        store = SimpleNamespace(
            get=AsyncMock(return_value=session),
        )

        with patch.object(sushi_server, "session_store", store):
            result = await sushi_server.chat(
                sushi_server.ChatRequest(
                    conversation_id=conversation_id,
                    guest_session_id=guest_session_id,
                    message="Tell me about this product",
                ),
                None,
            )

        self.assertEqual(result["message"], "Here are the details.")
        self.assertEqual(result["pending_actions"], [])
        store.get.assert_awaited_once_with(
            None,
            None,
            None,
            conversation_id,
            guest_session_id,
        )

    async def test_customer_chat_preserves_account_context(self):
        conversation_id = uuid4()
        manager = SimpleNamespace(pending_actions=[])

        async def send_message(_message):
            manager.pending_actions.append({"action_id": "pending-action"})
            return "Cart details."

        manager.send_message = AsyncMock(side_effect=send_message)
        session = SimpleNamespace(
            manager=manager,
        )
        store = SimpleNamespace(
            get=AsyncMock(return_value=session),
        )

        with patch.object(sushi_server, "session_store", store):
            result = await sushi_server.chat(
                sushi_server.ChatRequest(
                    conversation_id=conversation_id,
                    customer_id="cust_123",
                    customer_token="customer-token",
                    customer_name="Customer",
                    message="Show my cart",
                ),
                None,
            )

        self.assertEqual(
            result["pending_actions"],
            [{"action_id": "pending-action"}],
        )
        store.get.assert_awaited_once_with(
            "cust_123",
            "customer-token",
            "Customer",
            conversation_id,
            None,
        )

    async def test_guest_chat_requires_a_session_id(self):
        with self.assertRaises(HTTPException) as error:
            await sushi_server.chat(
                sushi_server.ChatRequest(
                    conversation_id=uuid4(),
                    message="Hello",
                ),
                None,
            )

        self.assertEqual(error.exception.status_code, 400)
        self.assertEqual(error.exception.detail, "Guest session ID is required")

    async def test_customer_identity_and_token_must_be_paired(self):
        with self.assertRaises(HTTPException) as error:
            await sushi_server.chat(
                sushi_server.ChatRequest(
                    conversation_id=uuid4(),
                    customer_id="cust_123",
                    message="Show my cart",
                ),
                None,
            )

        self.assertEqual(error.exception.status_code, 400)
        self.assertEqual(error.exception.detail, "Invalid customer context")

    async def test_action_uses_the_same_conversation_session(self):
        conversation_id = uuid4()
        customer_id = "cust_123"
        action_id = "action-123"
        session = SimpleNamespace(
            action_manager=SimpleNamespace(
                cancel_action=Mock(),
            ),
        )
        store = SimpleNamespace(
            get=AsyncMock(return_value=session),
        )

        with patch.object(sushi_server, "session_store", store):
            result = await sushi_server.action(
                sushi_server.ActionRequest(
                    conversation_id=conversation_id,
                    customer_id=customer_id,
                    customer_token="customer-token",
                    action_id=action_id,
                    command="cancel",
                ),
                None,
            )

        self.assertEqual(result["status"], "cancelled")
        store.get.assert_awaited_once_with(
            customer_id,
            "customer-token",
            None,
            conversation_id,
        )
        session.action_manager.cancel_action.assert_called_once_with(
            action_id,
            customer_id,
        )

    async def test_guest_and_customer_sessions_use_separate_namespaces(self):
        sessions = []
        guest_session_id = uuid4()
        first_conversation_id = uuid4()
        second_conversation_id = uuid4()
        store = sushi_server.SushiSessionStore(rag_service=None)

        def create_session(_rag_service):
            session = SimpleNamespace(
                mcp_client=SimpleNamespace(set_customer_context=Mock()),
                connect=AsyncMock(),
                close=AsyncMock(),
            )
            sessions.append(session)
            return session

        with patch.object(
            sushi_server,
            "SushiSession",
            side_effect=create_session,
        ):
            guest = await store.get(
                None,
                None,
                None,
                first_conversation_id,
                guest_session_id,
            )
            same_guest = await store.get(
                None,
                None,
                None,
                first_conversation_id,
                guest_session_id,
            )
            fresh_guest = await store.get(
                None,
                None,
                None,
                second_conversation_id,
                guest_session_id,
            )
            customer = await store.get(
                "cust_123",
                "customer-token",
                "Customer",
                first_conversation_id,
            )
            fresh_customer = await store.get(
                "cust_123",
                "customer-token",
                "Customer",
                second_conversation_id,
            )

        self.assertIsNot(guest, customer)
        self.assertIs(guest, same_guest)
        self.assertIsNot(guest, fresh_guest)
        self.assertIsNot(customer, fresh_customer)
        self.assertEqual(
            list(store.sessions),
            [
                f"guest:{guest_session_id}:{first_conversation_id}",
                f"guest:{guest_session_id}:{second_conversation_id}",
                f"customer:cust_123:{first_conversation_id}",
                f"customer:cust_123:{second_conversation_id}",
            ],
        )
        self.assertEqual(
            sessions[0].mcp_client.set_customer_context.call_args_list,
            [unittest.mock.call(None), unittest.mock.call(None)],
        )
        self.assertEqual(
            sessions[2].mcp_client.set_customer_context.call_args_list,
            [unittest.mock.call(sushi_server.CustomerContext(
                customer_id="cust_123",
                customer_name="Customer",
                authenticated=True,
                customer_token="customer-token",
            ))],
        )


if __name__ == "__main__":
    unittest.main()
