class Greeter:
    def greet(self, name):
        return f"Hello, {name}!"


def compute_total(values):
    total = 0
    for value in values:
        total += value
    return total


def helper(flag):
    if flag:
        return "yes"
    return "no"
