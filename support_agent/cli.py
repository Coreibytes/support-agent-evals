import sys
from .agent import run, AnthropicModel
from .tools import Store

if __name__ == "__main__":
    msg = " ".join(sys.argv[1:]) or "Hi, where is my order 1002? jane@example.com"
    store = Store()
    r = run(msg, store, AnthropicModel())
    print(r.answer)
    print("\n-- trace --")
    for t in r.trace:
        print(t)
