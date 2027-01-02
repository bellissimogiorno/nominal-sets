"""Ask for a reply, then see what changes when two senders compete.

The π-calculus models communication by passing names. Here the client
sends the name of a channel so the server knows where to reply. All the
objects below describe actions. No sockets or threads are involved.

For sending channels as messages see Milner, Parrow and Walker,
A Calculus of Mobile Processes, I (1992).
https://doi.org/10.1016/0890-5401(92)90008-4

For the binding rules see Murdoch J. Gabbay, The π-Calculus in FM (2003).
https://doi.org/10.1007/978-94-017-0253-9_10

Try the exercises in README.md#pi
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#pi

Trace a private reply in ../docs/PI.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PI.md
"""

# Direct launches by path or module can fall back to the adjacent source.
if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    launcher = Path(__file__).resolve().with_name("__main__.py")
    if launcher.parent.name != "examples" or not launcher.is_file():
        raise SystemExit("Run this lesson in the full Nominal Sets source tree. "
                         "Keep the complete examples/ folder beside pyproject.toml, VERSION, src/ and optional/.")
    runner = run_path(str(launcher))
    raise SystemExit(runner["run_script"](__file__))

from nominal_sets import Name, support
from nominal_sets.pi import Parallel, Send, Stop, new, outcomes, receive, steps


WALKTHROUGH = "docs/PI.md"

TRY = (
    "steps(Parallel(final, receive(report, lambda _: Stop())))",
    "(Stop(),)",
    'The report now has a receiver. What if you replace report with Name("report")?',
)


def main() -> dict[str, object]:
    print(
        "How can a client tell a server where to reply?",
        "The pi-calculus models messages. A channel is like a mailbox address.",
        "A message can itself be an address. The objects here describe plans.",
        "",
        "1. Give the server a public mailbox.",
        sep="\n",
    )
    request, report, value = Name("request"), Name("report"), Name("answer")
    server = receive(request, lambda address: Send(address, value))
    print(
        "from nominal_sets import Name, support",
        "from nominal_sets.pi import Parallel, Send, Stop, new, receive",
        "from nominal_sets.pi import steps, outcomes",
        'request, report, value = Name("request"), Name("report"), Name("answer")',
        "server = receive(request, lambda address: Send(address, value))",
        "Each Name has its own identity. The text is a label.",
        "receive builds a plan to wait on request. Its lambda describes what",
        "to do with the address that arrives. Send(channel, message) waits",
        "for someone to read that message on the same channel.",
        "steps lists possible next states. Can the server move alone?",
        sep="\n",
    )
    print("steps(server) gives", steps(server))
    print("The empty tuple means no move is possible yet.")

    # Both builders run now. Their parameters are names marking the places
    # where a private channel and an incoming message will be used.
    def request_reply(reply):
        wait = receive(reply, lambda answer: Send(report, answer))
        return Send(request, reply, wait)

    print(
        "\n2. Make a private reply address for the client.",
        "def request_reply(reply):",
        "    wait = receive(reply, lambda answer: Send(report, answer))",
        "    return Send(request, reply, wait)",
        "",
        "client = new(request_reply)",
        sep="\n",
    )
    client = new(request_reply)
    print(
        "new gives the function a fresh Name that starts out private.",
        "The third argument to Send is what happens next. After sending its",
        "address, the client waits there and forwards the answer to report.",
        sep="\n",
    )

    print("\n3. Put the two plans side by side with Parallel. Who knows the address?")
    waiting, = steps(Parallel(client, server))
    print("waiting, = steps(Parallel(client, server))")
    print("The comma unpacks the only possible next state. The address has arrived.")
    # One opening gives the two plans a common representative of the private
    # address. Two separate openings would introduce different names.
    (private,), parties = waiting.scope.open()
    print("(private,), parties = waiting.scope.open()")
    print("Open the private part once to inspect both plans together.")
    shared = parties.left.channel == private == parties.right.channel
    print("parties.left.channel == private == parties.right.channel")
    print("Do both parties now use the same private address?", shared)
    print("support(waiting) finds the names still visible from outside.")
    print("Their labels are", sorted(n.hint for n in support(waiting)))
    print("The client and server can now communicate on their shared address.")
    final, = steps(waiting)
    print("final, = steps(waiting)")
    print(f"After the reply, the client offers '{final.message.hint}' on '{final.channel.hint}'.")
    print("Did the client forward the very name the server sent?")
    print("final == Send(report, value) gives", final == Send(report, value))
    print("The exercise tries a different reply with the same label.")
    print("steps(final) gives", steps(final), "because nobody has taken the report yet.")

    print("\n4. If two messages compete for one reader, which one gets through?")
    a, b = Name("a"), Name("b")
    offers = Parallel(Send(request, a), Send(request, b))
    reader = receive(request, lambda _: Stop())
    race = Parallel(offers, reader)
    print(
        'a, b = Name("a"), Name("b")',
        "offers = Parallel(Send(request, a), Send(request, b))",
        "reader = receive(request, lambda _: Stop())",
        "race = Parallel(offers, reader)",
        "The reader ignores its one message. Stop() means it has finished.",
        "outcomes(race) explores both possibilities. Read off the unsent message.",
        sep="\n",
    )
    for index, pending in enumerate(outcomes(race), 1):
        print(f"Outcome {index} leaves message {pending.message.hint} waiting.")
    print("The reader may take a or b. Whoever wins, the other sender stays blocked.")

    return {
        "request": request, "report": report, "value": value,
        "request_reply": request_reply, "client": client, "server": server,
        "waiting": waiting, "private": private, "parties": parties, "final": final,
        "a": a, "b": b, "offers": offers, "reader": reader, "race": race,
    }
