class Greeter:
    def welcome(self, name):
        return f"Hello, {name}!"


def compute_total(values):
    total = 0
    for value in values:
        total += value
    return total + 1


def helper(flag):
    return "yes" if flag else "no"


def new_utility(value):
    return value * 2
