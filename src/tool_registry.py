"""Which tools the model may call, their JSON schemas, and the permission policy.

The model only REQUESTS a tool call. This module checks the request and the program executes it.
Permission levels:
  "read"            - reads the catalogue, no side effects, runs automatically
  "needs_approval"  - has a side effect (writes a file); runs only if the user approves in the program
"""
from tools import check_stock, create_order_draft, estimate_delivery, search_products

# Arguments the model must never set. The program fills them in.
PROGRAM_ONLY_ARGS = {"user_id", "confirmed"}

TOOLS = {
    "search_products": {
        "function": search_products,
        "permission": "read",
        "schema": {
            "name": "search_products",
            "description": "Search the catalogues of all shops. Use short English keywords. "
                           "Returns products with product_id, shop_id, price_kzt and stock_status.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "English keywords, e.g. 'red roses' or 'black dress M'"},
                    "category": {"type": "string", "enum": ["flowers", "clothing", "accessories"]},
                    "max_price": {"type": "integer", "description": "Maximum price in tenge"},
                    "district": {"type": "string", "description": "Almaty district for delivery, e.g. 'Medeu'"},
                    "limit": {"type": "integer", "description": "Number of results, 1-10 (default 5)"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    "check_stock": {
        "function": check_stock,
        "permission": "read",
        "schema": {
            "name": "check_stock",
            "description": "Check if a product is available in a shop in the requested quantity.",
            "parameters": {
                "type": "object",
                "properties": {
                    "shop_id": {"type": "string", "description": "e.g. 'SHOP-FL1'"},
                    "product_id": {"type": "string", "description": "e.g. 'F1-101'"},
                    "quantity": {"type": "integer", "description": "1-20 (default 1)"},
                },
                "required": ["shop_id", "product_id"],
                "additionalProperties": False,
            },
        },
    },
    "estimate_delivery": {
        "function": estimate_delivery,
        "permission": "read",
        "schema": {
            "name": "estimate_delivery",
            "description": "Delivery cost and earliest possible date from one shop to an Almaty district.",
            "parameters": {
                "type": "object",
                "properties": {
                    "shop_id": {"type": "string"},
                    "district": {"type": "string"},
                    "date": {"type": "string", "description": "Requested delivery date, YYYY-MM-DD"},
                    "order_total_kzt": {"type": "integer",
                                        "description": "Sum of items from this shop, for free delivery (optional)"},
                },
                "required": ["shop_id", "district", "date"],
                "additionalProperties": False,
            },
        },
    },
    "create_order_draft": {
        "function": create_order_draft,
        "permission": "needs_approval",
        "schema": {
            "name": "create_order_draft",
            "description": "Save a local order draft. Call ONLY after the user clearly agreed to a summary. "
                           "The program will ask the user to approve before anything is saved.",
            "parameters": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "shop_id": {"type": "string"},
                                "product_id": {"type": "string"},
                                "quantity": {"type": "integer"},
                            },
                            "required": ["shop_id", "product_id", "quantity"],
                        },
                    },
                    "district": {"type": "string"},
                    "date": {"type": "string", "description": "Delivery date, YYYY-MM-DD"},
                },
                "required": ["items", "district", "date"],
                "additionalProperties": False,
            },
        },
    },
}


def openai_tool_specs() -> list:
    """Tool descriptions in the OpenAI format, for llm.bind_tools(...)."""
    return [{"type": "function", "function": t["schema"]} for t in TOOLS.values()]


def validate_call(name, args):
    """Returns None if the call is allowed, otherwise a short error text for the model."""
    if name not in TOOLS:
        return f"unknown tool '{str(name)[:50]}'; available tools: {', '.join(TOOLS)}"
    if not isinstance(args, dict):
        return "tool arguments must be a JSON object"
    params = TOOLS[name]["schema"]["parameters"]
    forbidden = PROGRAM_ONLY_ARGS & set(args)
    if forbidden:
        return f"argument(s) {', '.join(sorted(forbidden))} are set by the program, not by the assistant"
    unexpected = set(args) - set(params["properties"])
    if unexpected:
        return f"unexpected argument(s): {', '.join(sorted(unexpected))}"
    missing = [p for p in params["required"] if p not in args]
    if missing:
        return f"missing required argument(s): {', '.join(missing)}"
    return None


def execute(name, args, approve=None, user_id="demo-user") -> dict:
    """Validates and runs one tool call. Never raises: every problem becomes {"error": ...}.

    approve(name, args) -> bool is a function from the program (for example a yes/no question in the terminal).
    Without it, actions that need approval are refused (safe default).
    """
    problem = validate_call(name, args)
    if problem:
        return {"error": problem}
    tool = TOOLS[name]
    call_args = dict(args)
    if tool["permission"] == "needs_approval":
        if approve is None or approve(name, args) is not True:
            return {"created": False, "error": "the user did not approve this action; nothing was created"}
        call_args.update(user_id=user_id, confirmed=True)
    try:
        return tool["function"](**call_args)
    except Exception as e:  # a bug in a tool must not crash the agent
        return {"error": f"tool {name} failed: {type(e).__name__}"}
