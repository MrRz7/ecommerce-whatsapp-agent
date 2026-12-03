"""Interactive terminal entry point for the same Gemini agent used on WhatsApp."""
import argparse
import logging
from agent import reply

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--customer", default="demo-shopper")
    parser.add_argument("--message", help="Run one complete turn and exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if args.message:
        print(reply(args.customer, args.message))
    else:
        print("CodeMZ store | اكتب رسالتك | /exit")
        while True:
            try:
                line = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if line == "/exit":
                break
            if line:
                print(reply(args.customer, line))
