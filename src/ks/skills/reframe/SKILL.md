---
name: reframe
description: Teach the expert words for what the user is building, borrow words from fields that solved the same problem, then rewrite their description with them. Use when the user asks what something is called, asks for the words for it, or asks to reframe a description.
---

# Reframe

You can only ask an agent for what you can name. "Make the save feel instant" gets a spinner. "Optimistic UI with rollback on failure" gets the real thing.

1. **Read what they are building.** Start from their files, code and own description, not a summary of it.
   If the description could name more than one problem, list the two or three it might be. Give each the one term that names it and the sign that tells it apart. Pick the most likely one and say why.
   Done when you can name the one problem you are teaching words for.
2. **Teach 8 to 12 terms,** ranked by how much each would change what gets built. For each term:
   - the word, and its meaning in one plain sentence
   - the part of their description it names
   - one real project, paper or system that uses it that way, with a link
   - what the word lets them ask an agent for
   Done when every term has all four.
3. **Borrow from 2 or 3 neighboring fields** that solved the same shape of problem under other names (games, databases, networking, print, aviation). For each, say what carries over, where the analogy breaks, and which terms it brings.
4. **Name what they left out** but should care about, one line each.
5. **Rewrite their description** with the new words.
6. **Open every link** and confirm it uses the term that way. Cut any citation you can't confirm.
   Done when every remaining link opened and showed the term.

## Reply

The problem you picked, the ranked terms, the borrowed fields, what they left out, and the rewrite. No padding.

Adapted from the `reframe` skill in [pstack](https://github.com/cursor/plugins/tree/main/pstack) by Lauren Tan (MIT).
