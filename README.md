<a href="https://github.com/ejportega/ejportega/blame/main/mind/mind.svg#L3"><picture><source media="(prefers-color-scheme: dark)" srcset="mind/mind.svg#dark"><img src="mind/mind.svg#light" width="100%" alt="A small neural network, live. Questions are typed at the top, light runs through its neurons, and the answers appear on a GitHub contribution graph. Who made you? Enrique. What is he? Engineer. Is this a gif? No. So what are you? CSS. How many weights? 10,283. What does he build? Software. What does he teach it? To think. Who am I? It has no idea."></picture></a>

### That's not a GIF. It's a neural network, and your browser is running it.

GitHub strips scripts out of a README, but an image can bring its own stylesheet, and CSS can do arithmetic. So I trained a network whose 10,283 weights *are* the CSS. It reads each question one keystroke at a time and works out its answer again for every frame you see. [Look at the source.](https://github.com/ejportega/ejportega/blame/main/mind/mind.svg#L3)

I'm Enrique, a senior software engineer. I build intelligent systems, from the model to the product around it, and I'm happiest when the constraints say it can't be done.

## It doesn't know you. Teach it.

<a href="https://github.com/ejportega/ejportega/issues/new?title=Teach+it+my+name&body=Press+Create+and+the+network+will+learn+your+username.+It+replies+here+in+about+a+minute."><img src="mind/teach.svg" height="40" alt="Teach it my name"></a>

Press the button and submit the issue. A workflow trains the network on your username, and a few minutes later it knows who you are, in front of everyone who visits this page.

There's a catch. 10,283 weights can only hold so much, so every new name overwrites a little of the ones before it. It's called catastrophic forgetting, and this is what it will do to you:

<picture><source media="(prefers-color-scheme: dark)" srcset="mind/fade.svg#dark"><img src="mind/fade.svg#light" width="100%" alt="The network's answer to a name it was taught: perfect at first, smudged after 3 more people, half gone after 8, unreadable after 20."></picture>

### Who it remembers right now

<picture><source media="(prefers-color-scheme: dark)" srcset="mind/people.svg#dark"><img src="mind/people.svg#light" width="100%" alt="The network's current answers for the last people who taught it their names, each with how much of the name is left."></picture>

It never forgets who made it, because it rehearses that in every lesson. If it forgets you, teach it again. Or follow me, I have a better memory.

## How it works

A neuron is one line of CSS. So is a square:

```css
--a: sin(.47*var(--A) - .12*var(--B) + …);       /* a neuron reads the 24 before it */
opacity: calc(.06*var(--a) + .11*var(--b) - …);  /* a square reads the last 24 neurons */
```

- **The activation functions came with the browser.** Neurons use `sin()`. Squares use nothing at all, because `opacity` already clamps itself between 0 and 1.
- **The image is the checkpoint.** There is no weights file. Training [reads the numbers out of the stylesheet](mind/draw.py), runs [gradient descent in plain NumPy](mind/net.py), and writes them back.
- **It doesn't wait for the question mark.** The garbled words between answers aren't an effect. They're its best guess at half a question.
- **The browser is held to it.** [A test](mind/test_mind.py) runs the network in Chrome and in Python, and fails if any of the 371 squares disagree.

Ask it something yourself:

```sh
git clone https://github.com/ejportega/ejportega && cd ejportega
pip install numpy
python3 mind "who made you?"
```
