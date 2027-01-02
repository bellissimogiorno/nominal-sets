"""What can a listener learn by comparing two messages?

One name can connect a message with the program that runs next. Opening
both parts together lets us test whether the next message repeats the name.

Murdoch J. Gabbay, The π-Calculus in FM (2003), §3.2, Figure 1.
https://doi.org/10.1007/978-94-017-0253-9_10

Try the exercises in README.md#pi_fm
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#pi_fm

Follow the transition rules in ../docs/PI_FM.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PI_FM.md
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

from nominal_sets import Name
from nominal_sets.pi import Parallel, Process, Send, Tau, new, receive, steps
from nominal_sets.pi_fm import Output, bisimilar, transitions


WALKTHROUGH = "docs/PI_FM.md"

TRY = (
    "bisimilar(handshake, report)",
    "False",
    "The comparison counts silent steps too. Try putting Tau(report) in place of report.",
)


def repeats_channel(sender: Process) -> bool:
    """Do the first two sends offer the same address?

    At each step the listener must see exactly one possible action, a send.
    An input also has a message field, but it stands for a parameter whose
    value the listener would have to supply.
    """
    messages = []
    for step in ("first", "second"):
        moves = transitions(sender)
        if len(moves) != 1:
            raise ValueError(f"Expected one send at the {step} step. Found {len(moves)} possible actions.")
        # Open once so the offered address and the next plan still agree.
        _, (action, sender) = moves[0].open()
        if not isinstance(action, Output):
            raise ValueError(f"Expected a send at the {step} step. Got {type(action).__name__}.")
        messages.append(action.message)
    return messages[0] == messages[1]


def main() -> dict[str, object]:
    print(
        "Two messages arrive. Did the sender give us the same address twice?",
        "The pi-calculus describes programs that exchange messages. Here each",
        "message is an address. A Name gives an address its own identity,",
        "even if another address has the same label.",
        "FM stands for Fraenkel–Mostowski. The idea we will use is to keep",
        "one name shared by a message and the plan that follows it.",
        "",
        "1. Plan two different ways to send addresses on a public channel.",
        sep="\n",
    )
    a = Name("public")
    shared = new(lambda r: Send(a, r, Send(a, r)))
    separate = new(lambda r: Send(a, r, new(lambda s: Send(a, s))))
    print(
        "from nominal_sets import Name",
        "from nominal_sets.pi import Parallel, Send, Tau, new, receive, steps",
        "from nominal_sets.pi_fm import bisimilar, transitions",
        'a = Name("public")',
        "shared = new(lambda r: Send(a, r, Send(a, r)))",
        "separate = new(lambda r: Send(a, r, new(lambda s: Send(a, s))))",
        "Think of channel a as a public mailbox. Send(a, r, next_plan)",
        "offers r on a, then follows next_plan. With no next plan it stops.",
        "Each new gives its function a fresh private address. Sending it",
        "reveals it to the listener. Which program needs a second address?",
        sep="\n",
    )

    print("\n2. Look at the first offer from shared.")
    print("steps lists the moves a program can make on its own.")
    print("steps(shared) gives", steps(shared), "because sending needs a receiver.")
    print("transitions shows what an outside listener could accept.")
    first, = transitions(shared)
    r, (offer, after) = first.open()
    print(
        "first, = transitions(shared)",
        "r, (offer, after) = first.open()",
        "The comma unpacks one choice. first is an Abs, a template with one",
        "name shared by an Output describing the offer and the plan that follows.",
        "Open it once to get both parts with the same address r.",
        sep="\n",
    )
    print("offer.message == r gives", offer.message == r)
    print("after == Send(a, r) gives", after == Send(a, r))

    print(
        "\n3. Compare the two messages. Can the listener tell the plans apart?",
        "In both plans the mailbox (.channel) stays a. The helper",
        "repeats_channel checks the addresses inside the messages (.message).",
        sep="\n",
    )
    for label, sender in (("shared", shared), ("separate", separate)):
        again = repeats_channel(sender)
        description = "send r, then send r again" if again else "send r, then send a new s"
        print(f"repeats_channel({label}) gives {again}. We see {description}.")
    print("bisimilar asks if each program can match every step of the other")
    print("and keep matching afterwards. Only shared repeats an address.")
    print("Can a listener distinguish the two?", not bisimilar(shared, separate))

    print(
        "\n4. Does a private exchange count as a step?",
        "Parallel puts two plans together. receive waits on the private channel k",
        "and forwards the address it gets. Only the final report is public.",
        sep="\n",
    )
    handshake = new(lambda k: Parallel(Send(k, a), receive(k, lambda x: Send(a, x))))
    report = Send(a, a)
    print(
        "handshake = new(lambda k: Parallel(",
        "    Send(k, a), receive(k, lambda x: Send(a, x))))",
        "report = Send(a, a)",
        "The public address a is both the channel and the message sent on it.",
        "Tau(report) takes one silent step and then offers the report.",
        sep="\n",
    )
    print("bisimilar(handshake, Tau(report)) gives", bisimilar(handshake, Tau(report)))
    print("Both plans take one internal step before offering the same report.")

    return {
        "a": a, "shared": shared, "separate": separate, "first": first,
        "r": r, "offer": offer, "after": after, "handshake": handshake, "report": report,
    }
