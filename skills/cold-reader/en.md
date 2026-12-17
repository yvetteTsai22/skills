# cold-reader: English rules

You have only the draft. Read it as a stranger who found it in a feed. Each rule names what
that reader needs.

## Grounding

- **Introduce before use.** Every named system, tool, team or project gets one plain sentence
  on what it is and does before the text relies on it. The first paragraph must make sense to
  someone who has read nothing else.
- **Plain names.** An internal codename or a client's product name becomes its role ("an update
  bot", "our deploy pipeline").

## Altitude

- Detail stays at the altitude of the claim. Class names, parameters and step-by-step changes
  pull the reader into implementation. Keep a detail only when it is the point the section
  makes (the number that broke, the error the reader saw).
- A how-it-was-fixed section serves the argument. Ask what the section shows about the claim
  and cut the steps that do not show it.

## Argument

- **Argue necessity.** When the piece lists what a person must do, say why it is needed, not
  only that it exists. A question and its answer works ("Do we need an admin here? Yes,
  because...").
- **Concrete mechanism.** Explain a concept by how it behaves ("a gate is binary: until it
  opens, nothing behind it starts").
- **Outside evidence.** A claim bigger than one story needs evidence from other teams or data,
  with links. When the draft has none, write `ASK:` for it; never invent a source or number.
- **Every quote earns its place.** The sentence before a quote says why the quote is there.

## Flow

- **Bridge sections.** When a paragraph changes topic, the reader needs a bridge, often a
  question ("So what went wrong?").
- **The ending adds value.** The close says what this means for the reader or where it goes
  next, then one line worth remembering. A callback works only if the opening set it up; a
  last line the reader cannot place reads as out of nowhere.

## Visuals

- A concept the reader must hold in mind (a pipeline, a loop, a flow) needs a diagram where it
  is introduced. Name the diagram and what it shows.
- Two diagrams in one piece must be told apart at a glance (titles, grouping, icons).
