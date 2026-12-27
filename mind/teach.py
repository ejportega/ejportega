"""Teaches the network names, then redraws it.

    python3 mind/teach.py                 start over from random weights
    python3 mind/teach.py octocat         teach it one name, locally
    python3 mind/teach.py --fade          redraw fade.svg, the picture of a name being forgotten
    python3 mind/teach.py --issues        answer every open "Teach it my name" issue (runs in Actions)

There is no replay of old names. The network rehearses who made it, learns the new name with plain
gradient descent, and whatever that does to everybody else's name is what gets published.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

import draw
from net import WEIGHTS, Net

HERE = Path(__file__).parent
MIND, WALL, FADE, BUTTON, PEOPLE = (HERE / f for f in ("mind.svg", "people.svg", "fade.svg", "teach.svg", "people.json"))
OWNER = "ejportega"

CORE = [
    ("who made you?", "ENRIQUE"),
    ("what is he?", "ENGINEER"),
    ("is this a gif?", "NO"),
    ("so what are you?", "CSS"),
    ("how many weights?", f"{WEIGHTS:,}"),
    ("what does he build?", "SOFTWARE"),
    ("what does he teach it?", "TO THINK"),
]
STRANGER = "who am i?"  # never taught, so the answer is always a guess


def ask(login):
    return f"who is @{login if len(login) <= 18 else login[:17] + '…'}?"


def newborn():
    net = Net.newborn()
    net.study(CORE, steps=3000, rate=0.01)
    return net.rounded()


def teach(net, login, people):
    """One lesson. Returns the new network and a note about what it cost."""
    others = [p for p in people if p != login][-11:]
    before = {p: net.recall(ask(p), p) for p in others}
    student = Net(net.layers)
    steps = student.study([*CORE, (ask(login), login)], steps=2000, rate=0.004)
    student = student.rounded()

    assert min(student.recall(q, a) for q, a in CORE) > 0.99, "it forgot who made it"
    assert student.recall(ask(login), login) > 0.95, f"it could not learn {login}"
    cost = {p: (before[p], student.recall(ask(p), p)) for p in others}
    return student, {"steps": steps, "cost": cost}


def publish(net, people):
    """People are stored oldest first, so the newest are at the end."""
    questions = [q for q, _ in CORE] + [ask(p) for p in people[-2:]] + [STRANGER]
    entries = [(STRANGER, "never taught", net.answer(STRANGER))]
    entries += [(ask(p), f"{net.recall(ask(p), p):.0%}", net.answer(ask(p))) for p in people[:-12:-1]]
    count = f"{len(people):,} names taught so far, newest first" if len(people) != 1 else "1 name taught so far"

    MIND.write_text(draw.hero(net, questions))
    WALL.write_text(draw.cards(entries, count))
    BUTTON.write_text(draw.button("Teach it my name"))
    PEOPLE.write_text(json.dumps(people, indent=1) + "\n")


def fade(newcomers=20, runs=20):
    """Teach a copy one name and then `newcomers` made-up ones, and draw what is left of the first.

    Names differ in how fast they go, so this films the run that ends up closest to the average.
    """
    moments, films = (0, 3, 8, newcomers), []
    question, word = ask("you"), "YOUR NAME"
    for seed in range(runs):
        rng = np.random.default_rng(seed)
        net = Net(newborn().layers)
        net.study([*CORE, (question, word)], steps=2000, rate=0.004)
        frames = [net.rounded()]
        for _ in range(newcomers):
            login = "".join(rng.choice(list("abcdefghijklmnopqrstuvwxyz0123456789"), size=rng.integers(4, 13)))
            frames.append(teach(frames[-1], login, [])[0])
        films.append([frames[m] for m in moments])
    recalls = np.array([[net.recall(question, word) for net in film] for film in films])
    typical = films[np.abs(recalls - recalls.mean(0)).sum(1).argmin()]
    captions = ["right after your lesson", *(f"{m} people later" for m in moments[1:])]
    entries = [(c, f"{n.recall(question, word):.0%}", n.answer(question)) for c, n in zip(captions, typical)]
    FADE.write_text(draw.cards(entries, f"Simulated with {newcomers} invented visitors, the most typical of {runs} runs"))
    return dict(zip(moments, recalls.mean(0).round(2).tolist()))


# --- GitHub ----------------------------------------------------------------------------------------


def run(*command, **options):
    return subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE, **options).stdout.strip()


def reply_to(login, note, commit):
    repo = os.environ["GITHUB_REPOSITORY"]
    image = f"https://raw.githubusercontent.com/{repo}/{commit}/mind/people.svg"
    text = f"**I know you now, @{login}.** It took {note['steps']} steps of gradient descent.\n\n"
    text += (
        f'<picture><source media="(prefers-color-scheme: dark)" srcset="{image}#dark">'
        f'<img src="{image}#light" alt="What the network remembers right now"></picture>\n\n'
    )
    if note["cost"]:
        # Backticks, not an @: being forgotten should not send anyone a notification.
        loser, (was, now) = max(note["cost"].items(), key=lambda item: item[1][0] - item[1][1])
        if was - now >= 0.01:
            text += f"Making room for you blurred `{loser}` from {was:.0%} to {now:.0%}. "
    return text + f"You're on [the profile](https://github.com/{OWNER}) in about five minutes, until enough other people come along."


def answer_issues():
    """Handles every waiting issue in one go, so a queue of visitors never loses anyone."""
    fields = "number,title,author"
    waiting = json.loads(run("gh", "issue", "list", "--state", "open", "--limit", "200", "--json", fields))
    net, people, replies = draw.load(MIND), json.loads(PEOPLE.read_text()), []

    for issue in sorted(waiting, key=lambda i: i["number"]):
        title, login = issue["title"].strip().lower(), issue["author"]["login"]
        if issue["author"].get("is_bot"):
            continue
        if title.startswith("teach it my name"):
            if login in people and net.recall(ask(login), login) > 0.9:
                replies.append((issue, lambda _, who=login: f"I still know you, @{who}. Come back when I've started to forget."))
                continue
            net, note = teach(net, login, people)
            people = [p for p in people if p != login] + [login]
            replies.append((issue, lambda commit, who=login, note=note: reply_to(who, note, commit)))
        elif title.startswith("forget @") and login == OWNER:
            name = title.removeprefix("forget @")
            people = [p for p in people if p.lower() != name]
            replies.append((issue, lambda _, name=name: f"Who's `{name}`?"))

    if not replies:
        return
    publish(net, people)
    run("git", "add", "mind")
    if run("git", "status", "--porcelain", "--untracked-files=no"):
        run("git", "commit", "-m", "Learn " + ", ".join(f"#{issue['number']}" for issue, _ in replies))
        run("git", "push")
    commit = run("git", "rev-parse", "HEAD")
    for issue, text in replies:
        run("gh", "issue", "comment", str(issue["number"]), "--body-file", "-", input=text(commit))
        run("gh", "issue", "close", str(issue["number"]))


def main(args):
    if args == ["--issues"]:
        return answer_issues()
    if args == ["--fade"]:
        return print(fade())
    if not args:
        net, people = newborn(), []
        args = [OWNER]
    else:
        net, people = draw.load(MIND), json.loads(PEOPLE.read_text())
    for login in args:
        net, note = teach(net, login, people)
        people = [p for p in people if p != login] + [login]
        print(f"{login}: {note['steps']} steps")
        for name, (was, now) in note["cost"].items():
            print(f"  {name}: {was:.0%} -> {now:.0%}")
    publish(net, people)


if __name__ == "__main__":
    main(sys.argv[1:])
