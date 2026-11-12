from test_referral_rewards import load_reward_functions


def main():
    _, _, calculate = load_reward_functions(include_earning=True)

    gold = {'memberLevel': 'gold', 'todayEarnings': 99, 'watchEarnings': 1000, 'totalEarnings': 1200, 'referralEarnings': 200}
    actual, _ = calculate(gold, 5)
    assert actual == 1

    fresh_gold = {'memberLevel': 'gold', 'todayEarnings': 0, 'watchEarnings': 0, 'totalEarnings': 0, 'referralEarnings': 0}
    actual, _ = calculate(fresh_gold, 5)
    assert actual == 1

    diamond = {'memberLevel': 'diamond', 'todayEarnings': 149, 'watchEarnings': 5000, 'totalEarnings': 5200, 'referralEarnings': 200, 'inviterId': 'A'}
    actual, _ = calculate(diamond, 5)
    assert actual == 1

    ordinary = {'memberLevel': 'none', 'todayEarnings': 0, 'watchEarnings': 0.4, 'totalEarnings': 200.4, 'referralEarnings': 200}
    actual, _ = calculate(ordinary, 1)
    assert actual == 0.1

    print('earning cap tests passed')


if __name__ == '__main__':
    main()
