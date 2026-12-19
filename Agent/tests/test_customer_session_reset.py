import unittest
from unittest.mock import Mock

from app.main import _authenticate_customer
from app.main import _parse_login_command
from app.agent.conversation import ConversationManager
from app.agent.prompts import SYSTEM_PROMPT
from app.memory import history
from app.memory import state
from app.mcp.action_manager import ActionManager
from app.mcp.client import CustomerContext
from app.mcp.client import SpreeMCPClient


class FakeMCPSession:

    def __init__(self):
        self.call_count = 0

    async def call_tool(self, tool_name, arguments):
        self.call_count += 1
        return object()


def create_customer_session():
    action_manager = ActionManager()
    manager = ConversationManager(
        llm=object(),
        rag_service=None,
        mcp_client=None,
        action_manager=action_manager,
    )
    mcp_client = SpreeMCPClient()

    return action_manager, manager, mcp_client


class CustomerSessionResetTests(unittest.TestCase):

    def test_reset_clears_customer_specific_conversation_state(self):
        action_manager = ActionManager()
        manager = ConversationManager(
            llm=object(),
            rag_service=None,
            mcp_client=None,
            action_manager=action_manager,
        )

        manager.messages.append({
            "role": "user",
            "content": "Customer A's private conversation",
        })
        manager.summary = "Customer A's summary"
        manager.customer_state["category"] = "Customer A's category"
        manager.pending_actions.append({
            "action_id": "customer-a-action",
        })
        action_manager.create_pending_action(
            customer_id="customer-a",
            action_type="create_wishlist",
            arguments={},
        )

        manager.reset_customer_session()

        self.assertEqual(
            manager.messages,
            history.create_history(SYSTEM_PROMPT),
        )
        self.assertEqual(manager.summary, "")
        self.assertEqual(
            manager.customer_state,
            state.create_customer_state(),
        )
        self.assertEqual(manager.pending_actions, [])
        self.assertEqual(action_manager.pending_actions, {})


class LoginCommandParsingTests(unittest.TestCase):

    def test_accepts_password_after_email(self):
        email, password = _parse_login_command(
            ["login", "customer@example.com", "secret"]
        )

        self.assertEqual(email, "customer@example.com")
        self.assertEqual(password, "secret")

    def test_accepts_password_with_spaces(self):
        email, password = _parse_login_command(
            ["login", "customer@example.com", "secret with spaces"]
        )

        self.assertEqual(email, "customer@example.com")
        self.assertEqual(password, "secret with spaces")

    def test_password_is_optional_for_hidden_prompt(self):
        email, password = _parse_login_command(
            ["login", "customer@example.com"]
        )

        self.assertEqual(email, "customer@example.com")
        self.assertIsNone(password)


class CustomerAuthenticationLifecycleTests(
    unittest.IsolatedAsyncioTestCase
):

    def test_failed_switch_clears_a_context_and_old_action(self):
        action_manager, manager, mcp_client = create_customer_session()
        spree_client = Mock()

        def failed_login(email, password):
            if email == "customer-a@example.com":
                return {
                    "token": "customer-a-token",
                    "user": {
                        "id": "customer-a",
                        "full_name": "Customer A",
                    },
                }

            self.assertIsNone(mcp_client.get_customer_context())
            self.assertEqual(
                manager.messages,
                history.create_history(SYSTEM_PROMPT),
            )
            self.assertEqual(manager.summary, "")
            self.assertEqual(
                manager.customer_state,
                state.create_customer_state(),
            )
            self.assertEqual(manager.pending_actions, [])
            self.assertEqual(action_manager.pending_actions, {})
            raise RuntimeError("Customer B login failed")

        spree_client.login_customer.side_effect = failed_login

        _authenticate_customer(
            spree_client,
            mcp_client,
            manager,
            "customer-a@example.com",
            "password-a",
        )

        manager.messages.append({
            "role": "user",
            "content": "Customer A's private conversation",
        })
        manager.summary = "Customer A's summary"
        manager.customer_state["category"] = "Customer A's category"
        pending = action_manager.create_pending_action(
            customer_id="customer-a",
            action_type="create_wishlist",
            arguments={},
        )
        manager.pending_actions.append(pending)

        with self.assertRaisesRegex(
            RuntimeError,
            "Customer B login failed",
        ):
            _authenticate_customer(
                spree_client,
                mcp_client,
                manager,
                "customer-b@example.com",
                "wrong-password",
            )

        self.assertIsNone(mcp_client.get_customer_context())
        self.assertFalse(mcp_client.is_authenticated())

        with self.assertRaisesRegex(ValueError, "Action not found"):
            action_manager.confirm_action(
                pending["action_id"],
                "customer-a",
            )

    async def test_failed_switch_cannot_use_a_old_token(self):
        action_manager, manager, mcp_client = create_customer_session()
        fake_session = FakeMCPSession()
        mcp_client.session = fake_session

        spree_client = Mock()

        def login(email, password):
            if email == "customer-a@example.com":
                return {
                    "token": "customer-a-token",
                    "user": {
                        "id": "customer-a",
                        "full_name": "Customer A",
                    },
                }

            raise RuntimeError("Customer B login failed")

        spree_client.login_customer.side_effect = login

        _authenticate_customer(
            spree_client,
            mcp_client,
            manager,
            "customer-a@example.com",
            "password-a",
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Customer B login failed",
        ):
            _authenticate_customer(
                spree_client,
                mcp_client,
                manager,
                "customer-b@example.com",
                "wrong-password",
            )

        with self.assertRaisesRegex(
            PermissionError,
            "Customer login is required",
        ):
            await mcp_client.call_tool("get_active_cart", {})

        self.assertEqual(fake_session.call_count, 0)

    def test_successful_switch_installs_b_and_resets_a_session(self):
        action_manager, manager, mcp_client = create_customer_session()
        spree_client = Mock()
        spree_client.login_customer.side_effect = [
            {
                "token": "customer-a-token",
                "user": {
                    "id": "customer-a",
                    "full_name": "Customer A",
                },
            },
            {
                "token": "customer-b-token",
                "user": {
                    "id": "customer-b",
                    "full_name": "Customer B",
                },
            },
        ]

        _authenticate_customer(
            spree_client,
            mcp_client,
            manager,
            "customer-a@example.com",
            "password-a",
        )

        manager.messages.append({
            "role": "user",
            "content": "Customer A's private conversation",
        })
        manager.summary = "Customer A's summary"
        manager.customer_state["category"] = "Customer A's category"
        pending = action_manager.create_pending_action(
            customer_id="customer-a",
            action_type="create_wishlist",
            arguments={},
        )
        manager.pending_actions.append(pending)

        _authenticate_customer(
            spree_client,
            mcp_client,
            manager,
            "customer-b@example.com",
            "password-b",
        )

        context = mcp_client.get_customer_context()
        self.assertEqual(context.customer_id, "customer-b")
        self.assertEqual(context.customer_token, "customer-b-token")
        self.assertTrue(context.authenticated)
        self.assertEqual(
            manager.messages,
            history.create_history(SYSTEM_PROMPT),
        )
        self.assertEqual(manager.summary, "")
        self.assertEqual(
            manager.customer_state,
            state.create_customer_state(),
        )
        self.assertEqual(manager.pending_actions, [])
        self.assertEqual(action_manager.pending_actions, {})

    def test_invalid_authentication_responses_leave_unauthenticated(self):
        invalid_responses = [
            {
                "user": {"id": "customer-b"},
            },
            {
                "token": "",
                "user": {"id": "customer-b"},
            },
            {
                "token": "customer-b-token",
            },
            {
                "token": "customer-b-token",
                "user": {},
            },
            {
                "token": "customer-b-token",
                "user": [],
            },
            ["malformed"],
        ]

        for auth_result in invalid_responses:
            with self.subTest(auth_result=auth_result):
                action_manager, manager, mcp_client = (
                    create_customer_session()
                )
                mcp_client.set_customer_context(CustomerContext(
                    customer_id="customer-a",
                    authenticated=True,
                    customer_token="customer-a-token",
                ))
                manager.messages.append({
                    "role": "user",
                    "content": "Customer A's private conversation",
                })
                spree_client = Mock()
                spree_client.login_customer.return_value = auth_result

                with self.assertRaises(ValueError):
                    _authenticate_customer(
                        spree_client,
                        mcp_client,
                        manager,
                        "customer-b@example.com",
                        "password-b",
                    )

                self.assertIsNone(mcp_client.get_customer_context())
                self.assertFalse(mcp_client.is_authenticated())
                self.assertEqual(
                    manager.messages,
                    history.create_history(SYSTEM_PROMPT),
                )


if __name__ == "__main__":
    unittest.main()
