from pathlib import Path


SOURCE_PATH = Path(__file__).parents[1] / "deploy" / "upload-server.py"
SERVER_START = "ThreadingHTTPServer(('127.0.0.1', 3100), UploadHandler).serve_forever()"


def load_reward_functions(include_earning=False):
    source = SOURCE_PATH.read_text(encoding="utf-8").rsplit(SERVER_START, 1)[0]
    namespace = {}
    exec(compile(source, str(SOURCE_PATH), "exec"), namespace)
    result = namespace["credit_referral_reward"], namespace["reconcile_referral_rewards"]
    return result + (namespace["calculate_watch_earning"],) if include_earning else result


def main():
    credit, reconcile = load_reward_functions()
    users = [
        {"id": "A", "balance": 5, "totalEarnings": 5, "memberLevel": "diamond"},
        {"id": "B", "inviterId": "A", "memberLevel": "none"},
        {"id": "C", "inviterId": "A", "memberLevel": "gold"},
    ]
    data = {"users": users}

    assert credit(data, users[1]) is False
    assert credit(data, users[2]) is True
    assert users[0]["balance"] == 205
    assert users[0]["totalEarnings"] == 205
    assert users[0]["referralEarnings"] == 200

    assert credit(data, users[2]) is False
    assert users[0]["balance"] == 205

    users[1]["memberLevel"] = "diamond"
    assert reconcile(data) is True
    assert users[0]["balance"] == 405
    assert reconcile(data) is False
    assert users[0]["balance"] == 405
    print("referral reward tests passed")


if __name__ == "__main__":
    main()
