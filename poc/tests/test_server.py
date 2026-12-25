from refund_assistant import server


def test_status_lists_documents_and_tools():
    s = server.status()
    assert s["documents"] and all(d["chunks"] > 0 for d in s["documents"])
    assert {t["name"] for t in s["tools"]} >= {"get_order_status", "create_refund_request"}
    assert s["toggles"]["INPUT_GUARD"] == "on"
