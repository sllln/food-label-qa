# Checklist for grade 100

Grades are only 0 / 50 / 100. Every box below must be ticked before submission.
Tick a box only when it is really done (`[x]`). Owner = who makes sure it is done.

Deadlines: **Registration Mon 30 Nov 23:59** · **Submission Sun 6 Dec 23:59** · Presentations weeks 13–14.

## A. Things that give 0 (team)

- [ ] Team registered in the shared Excel by 30 Nov; Status column shows **"Complete"** — Leader
- [ ] Application works and can be shown **live** with new input — Backend + Frontend
- [ ] All four deliverables exist: report PDF, presentation PDF, video link, repo link — Leader
- [ ] Submitted on time — everyone
- [ ] Team presents in class — everyone
- [ ] No fabricated numbers: every number comes from our own runs (results, latency, cost, time saved) — Evaluation
- [ ] No fabricated references: every paper opened and checked on Google Scholar / arXiv — each author
- [ ] Nothing copied from another team or source — everyone

## B. Things that give 0 (each student individually)

- [ ] Every member has their own row in the Excel Members sheet — each member
- [ ] Every member's tasks are written in the role table (report heading 8) — Leader
- [ ] Every member uploads the full submission **under their own account** by 6 Dec — each member
- [ ] Every member attends the presentation — each member
- [ ] Every member can explain any part of the architecture and code — each member

## C. Requirements R1–R10 (missing or partial → 50)

- [ ] **R1** Interactive UI (Streamlit/Gradio/FastAPI front end) accepts an uploaded image + question and returns a result — Frontend
- [ ] **R2** Live demo in the video and in class — Frontend
- [ ] **R3** Architecture diagram: every component, data flow, each model (name, provider/open-source, precision), external services, where each part runs; **matches the code** — Backend
- [ ] **R4** At least 5 academic sources directly related, verified — Model engineers (+ Evaluation)
- [ ] **R5** At least 3 alternatives in a comparison table (quality, latency, cost, privacy, effort) + justification incl. model choice (commercial vs open-source); at least one alternative measured — Model engineers
- [ ] **R6** Our own test set; task-appropriate metrics; results table — Data + Evaluation
- [ ] **R7** Gain and value in numbers (time saved, cost per query, accuracy gain) with how each was calculated — Evaluation
- [ ] **R8** Repo: README with setup + **single run command**, requirements.txt, no API keys, no large weights, link works — Backend
- [ ] **R9** Role table in the report consistent with the Excel — Leader
- [ ] **R10** AI usage statement in the report (table) + one AI usage slide — Leader (everyone logs in `docs/AI_USAGE.md`)

## D. Report (PDF) – first page and 9 headings in this order

- [ ] First page: title, Group No, team name, topic, every member's name + student ID, repo link, video link — Leader
- [ ] 1. Problem and Scope (problem, target user, what success looks like) — Data + Leader
- [ ] 2. Literature Review (≥5 sources, what they propose, relation to our work) — Model engineers
- [ ] 3. Alternative Methods (≥3, table, justification, model choice) — Model engineers
- [ ] 4. Technical Architecture (diagram + each component) — Backend
- [ ] 5. Implementation and Results (data, implementation, test set, metrics, results table) — Data, Model engineers, Evaluation
- [ ] 6. Gain and Value (numbers + calculations) — Evaluation
- [ ] 7. Limitations and Future Work (**at least one failure example**) — Frontend + Evaluation
- [ ] 8. Team and Roles (role table) — Leader
- [ ] 9. References and AI Usage Statement — Leader

## E. Presentation (PDF + live)

- [ ] Problem · literature · alternatives · architecture · **live demo** · results · gain/value · team roles · AI usage slide

## F. Video (≤ 2:00, only the first 2:00 are watched)

- [ ] 0:00–0:15 problem · 0:15–0:30 literature + alternatives · 0:30–0:50 architecture
- [ ] 0:50–1:40 live demo with **at least two different new inputs, one difficult case**
- [ ] 1:40–2:00 gain/value + conclusion
- [ ] Voice narration; YouTube (unlisted) or Drive ("anyone with the link"); link tested in a private window

## G. Final checks (5–6 Dec)

- [ ] Fresh clone → follow README → app runs (on a second computer)
- [ ] Architecture diagram matches the code
- [ ] `git log` / repo contains no `.env` or keys
- [ ] Every number in report, slides and video traced to a results file
- [ ] Every reference opened once more
