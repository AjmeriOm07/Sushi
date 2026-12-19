

import uuid
from copy import deepcopy
from datetime import datetime, timedelta, timezone


class ActionManager:

    ACTION_DESCRIPTIONS = {
        "add_to_cart": "Add {quantity} x variant {variant_id} to cart {cart_id}.",
        "remove_from_cart": (
            "Remove line item {line_item_id} from cart {cart_id}."
        ),
        "update_cart_quantity": (
            "Set line item {line_item_id} in cart {cart_id} "
            "to quantity {quantity}."
        ),
        "remove_wishlist_item": (
            "Remove {product_name} from {wishlist_name}."
        ),
    }

    APPROVAL_REQUIRED = {
        "create_wishlist",
        "add_wishlist_item",
        "remove_wishlist_item",
        "add_to_cart",
        "remove_from_cart",
        "update_cart_quantity",
    }

    # Map internal action names to actual MCP tool names.
    TOOL_MAPPING = {
        "create_wishlist": "create_wishlist",
    "add_wishlist_item": "add_wishlist_item",
    "remove_wishlist_item": "remove_wishlist_item",
    "add_to_cart": "add_to_cart",
    "remove_from_cart": "remove_from_cart",
    "update_cart_quantity": "update_cart_quantity",
    }

    def __init__(self, expiry_minutes=5):
        self.pending_actions = {}
        self.expiry_minutes = expiry_minutes

    def create_pending_action(
        self,
        customer_id: str,
        action_type: str,
        arguments: dict
    ):
        if action_type not in self.APPROVAL_REQUIRED:
            raise ValueError("This action does not support customer approval.")

        action_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        action = {
            "action_id": action_id,
            "customer_id": customer_id,
            "action_type": action_type,
            "arguments": deepcopy(arguments),
            "status": "pending",
            "created_at": now,
            "expires_at": now + timedelta(minutes=self.expiry_minutes),
        }

        self.pending_actions[action_id] = action
        description_template = self.ACTION_DESCRIPTIONS.get(action_type)
        description = (
            description_template.format(**arguments)
            if description_template is not None
            else f"Execute {action_type}."
        )

        return {
            "action_id": action_id,
            "action_type": action_type,
            "arguments": deepcopy(arguments),
            "description": description,
            "status": "pending",
            "expires_at": action["expires_at"].isoformat(),
        }

    def clear_pending_actions(self):
        """Discard all pending actions for the current customer session."""

        self.pending_actions.clear()

    def _get_valid_action(self, action_id, customer_id):
        action = self.pending_actions.get(action_id)

        if not action:
            raise ValueError("Action not found.")

        if action["customer_id"] != customer_id:
            raise PermissionError(
                "You cannot access another customer's action."
            )

        if datetime.now(timezone.utc) >= action["expires_at"]:
            if action["status"] == "pending":
                action["status"] = "expired"
            raise ValueError("Action has expired.")

        return action

    def confirm_action(self, action_id: str, customer_id: str):
        action = self._get_valid_action(action_id, customer_id)

        if action["status"] != "pending":
            raise ValueError("Action is no longer pending.")

        action["status"] = "confirmed"

        return action

    def cancel_action(self, action_id: str, customer_id: str):
        action = self._get_valid_action(action_id, customer_id)

        if action["status"] != "pending":
            raise ValueError("Action is no longer pending.")

        action["status"] = "cancelled"

        return {
            "action_id": action_id,
            "status": "cancelled",
        }

    async def execute_confirmed_action(
        self,
        action_id: str,
        customer_id: str,
        mcp_client
    ):
        action = self._get_valid_action(action_id, customer_id)

        if action["status"] != "confirmed":
            raise ValueError("Action must be confirmed before execution.")

        tool_name = self.TOOL_MAPPING.get(action["action_type"])

        if not tool_name:
            raise ValueError("Unsupported action.")
        if datetime.now(timezone.utc) >= action["expires_at"]:
            action["status"] = "expired"
            raise ValueError("Action has expired.")
        # Prevent the same action from being executed twice.
        action["status"] = "executing"

        try:
            result = await mcp_client.call_tool(
                tool_name,
                deepcopy(action["arguments"]),
                approved=True,
            )

            if result.is_error:
                action["status"] = "failed"
                raise RuntimeError("MCP tool execution failed.")

            structured_content = result.structured_content
            if (
                isinstance(structured_content, dict)
                and "error" in structured_content
            ):
                action["status"] = "failed"
                raise RuntimeError(str(structured_content["error"]))

            action["status"] = "executed"
            action["result"] = result

            return {
                "action_id": action_id,
                "action_type": action["action_type"],
                "status": "executed",
                "result": result,
            }

        except Exception:
            if action["status"] == "executing":
                action["status"] = "failed"
            raise
