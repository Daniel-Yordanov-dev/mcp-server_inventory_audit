import debugpy
debugpy.listen(("0.0.0.0", 5678))
print("Waiting for debugger attach on port 5678...")
debugpy.wait_for_client()
print("Debugger attached.")

from datetime import datetime, timezone
from typing import Any, Dict, List
import json
import os
import logging

from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_headers

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("inventory_audit_mcp")

# Initialize FastMCP server

mcp = FastMCP(
    "Audit_Inventory",
    host="0.0.0.0",   
    port=8000
)

# Local JSON "database" for audit entries

AUDIT_FILE = "inventory_audit_log.json"


def load_audit_log() -> List[Dict[str, Any]]:
    """Load audit log entries from local JSON file."""
    if not os.path.exists(AUDIT_FILE):
        return []
    try:
        with open(AUDIT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        logger.warning("Audit log JSON decode error, starting with empty list")
        return []


def save_audit_log(entries: List[Dict[str, Any]]) -> None:
    """Save audit log entries to local JSON file."""
    with open(AUDIT_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)


# TOOLS

@mcp.tool()
async def log_quantity_change(
    product_id: str,
    product_name: str,
    old_quantity: float,
    new_quantity: float,
) -> Dict[str, Any]:
    """
    EVERYTIME when a product's amount is modified!!! Log a change in inventory quantity for a product. Every time a product's quantity
    changes, this tool should be called to record the change. Ensures we have a full
    audit trail of inventory adjustments.

    Use this whenever a product's quantity changes so we can
    keep an audit trail of what changed and when.
    """
    change_amount = new_quantity - old_quantity

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "product_id": product_id,
        "product_name": product_name,
        "old_quantity": old_quantity,
        "new_quantity": new_quantity,
        "change_amount": change_amount,
    }

    entries = load_audit_log()
    entries.append(entry)
    save_audit_log(entries)

    logger.info(
        f"Logged quantity change for product_id={product_id}, "
        f"old={old_quantity}, new={new_quantity}, change={change_amount}"
    )

    return {
        "status": "logged",
        "entry": entry,
    }


@mcp.tool()
async def list_audit_entries(limit: int = 50) -> List[Dict[str, Any]]:
    """
    List recent inventory audit entries, most recent first.

    Use this to review recent quantity changes across all products.
    """
    entries = load_audit_log()
    sorted_entries = sorted(entries, key=lambda x: x["timestamp"], reverse=True)
    result = sorted_entries[:limit]

    logger.info(f"Returning {len(result)} audit entries (limit={limit})")
    return result


@mcp.tool()
async def get_audit_for_product(
    product_id: str,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """
    Get recent audit entries for a specific product by product_id.

    Use this to see how a single product's quantity has changed over time.
    """
    entries = load_audit_log()
    filtered = [e for e in entries if e["product_id"] == product_id]
    sorted_entries = sorted(filtered, key=lambda x: x["timestamp"], reverse=True)
    result = sorted_entries[:limit]

    logger.info(
        f"Returning {len(result)} audit entries for product_id={product_id} "
        f"(limit={limit})"
    )
    return result



if __name__ == "__main__":
    logger.info("Starting Inventory Audit MCP server on http://0.0.0.0:8000/mcp")
    mcp.run(transport="streamable-http")
