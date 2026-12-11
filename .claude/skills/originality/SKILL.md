---
name: originality
description: What makes a clip count as original on Instagram and YouTube, and what the top-performing campaign clips had in common - one edit per page, something added to every clip, no disguise tricks, hook-first headlines, and where reaction memes are allowed. Read before planning any batch (campaign-pack, trailer-clips, gamer-organic) and before the same moment goes to more than one page.
---

# Originality: findings from the viral-clip research

The user had these findings added on 11 Dec 2026. They come from a study of viral clips and of the top posts in the
campaigns we clip for. Read them before planning a batch.

**Precedence.** The rules in `CLAUDE.md`, each campaign's brief and rules.json, and the channel's playbook win over
anything here. Where a finding below clashes with a standing rule, the clash is named and the standing rule holds
until the user changes it.

## 1. One edit per page

- Never post the same file on two pages (@frameloots, Gamezzonee, Murphy, Charlie, or any other channel in
  `channels.json`). Instagram recommends only the first copy of a video it has seen. BroPacks bans identical
  videos across accounts.
- When one moment goes to several pages, each page gets its own cut: a different hook line, a different order of
  shots, or a different moment from the same source. Re-encoding, trimming a second or changing the text colour
  does not count as a different cut.
- Before a batch, check what the other pages already have from the same footage (their plans and `posted` flags).
  Name the cut each page gets in the plan.

## 2. Every clip adds something original

Each clip carries at least one thing that wasn't in the source:
- a hook line with a reaction or a fact (facts only from the brief, the official pages or the footage);
- the creator's facecam where the footage has it;
- a new story order (the result first, then how it happened);
- a meme framing (a POV line, a "nobody: / me:" setup) where the campaign's tone allows it;
- a voiceover only within the existing rule: the user's voice, recorded or cloned, goes on organic posts only,
  never on campaign posts, and never an AI voice where the campaign bans it.

A clip that is only a trimmed copy of the source fails this check, whatever its score.

## 3. No disguise tricks

Never use these to make a copy look new: 1.05x speed, pitch shift, mirror flip, added borders, grain, an added
watermark. Instagram and YouTube both say these are not enough to make a clip original. They also cost quality and
can break lip sync. The real change has to come from point 2.

## 4. Campaigns with gameplay and trailer folders

- What the research found: open on a gameplay moment with a bold headline in frame 1 (the stakes or a number),
  then 3 to 5 trailer shots as the payoff.
- The top Overwatch clips (39K to 97K views) were trailer-only, one moment each, with a reaction line above the
  picture.
- The top Marathon reel (542K) had a personality on top and gameplay below.
- **Clash with a standing rule:** the H4 recipe (`CLAUDE.md`, the trailer-clips skill) has ONE unbroken cinematic
  shot after the zoom, with no cut inside it. That is the user's own rule from 5 Dec 2026. Keep H4 for those
  campaigns until he says to switch. When offering a batch, the 3-to-5-shot payoff can be named as an option to
  test, not made by default.

## 5. Hook-first headline

A hook-first headline with the stakes or a number, on screen in the first frame, was the strongest pattern
across niches. This matches the standing @frameloots rule (full headline in a high-contrast box on frame 1). Use it
on every page unless the brief sets the text.

## 6. Reaction memes

A 0.5 to 1 second shocked face or short GIF right after the big moment.
- **Campaigns that allow outside clips, per the research:** Lacy, YourRAGE, Arky, Nogla, TJR.
- **Campaigns that don't:** MCOC, Marathon, Mumford & Sons, Ella Langley.
- **BroPacks:** his own reaction cam is allowed, outside memes are not.
- **On YouTube Shorts:** use reaction GIFs, never movie or TV scenes. Those draw copyright claims.

**Clashes with standing rules.** A meme is outside footage, so before adding one, check:
- `CLAUDE.md`: "Footage only from the campaign's official folder. Never use other creators' videos in a campaign
  post."
- The TJR rule: footage only from TJR's own sources, no AI footage.
- The @frameloots rule: no AI content, so no AI-made reaction faces.

Add a meme only when the campaign's own brief or rules.json allows outside clips for it, and say in the plan where
the meme comes from. If the brief is silent, ask the user before the first one on that campaign.

## Check before a batch goes out

- [ ] No file is planned for two pages; each page's cut is named.
- [ ] Every clip adds something from point 2.
- [ ] No speed change, pitch shift, flip, border, grain or watermark.
- [ ] Frame 1 has the headline with the stakes or a number.
- [ ] Any meme: the campaign allows outside clips, there is a source line in the plan, and it's a GIF (not a movie
      scene) on Shorts.
