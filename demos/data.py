"""Static fictional teaching examples. No live model output or source verification."""
TOPICS = [
 {"slug":"ai-education","title":"Should AI tutors be used in schools?","category":"Education","summary":"Balance personalised support against privacy, accuracy, and over-reliance."},
 {"slug":"remote-work","title":"Should companies make remote work the default?","category":"Business","summary":"Compare flexibility and access with coordination and team-learning costs."},
 {"slug":"renewable-energy","title":"Should cities prioritise renewable energy investment?","category":"Science & policy","summary":"Explore reliability, transition cost, public health, and long-term resilience."},
]
CHAT = {
 "question":"Should a small business publish fewer, more useful articles instead of publishing every day?",
 "responses":[
  {"label":"Model A · Strategy","position":"Prioritise usefulness over publishing frequency.","answer":"A smaller editorial calendar can work when every article answers a distinct customer question, demonstrates expertise, and is maintained as facts change. Daily publishing without a clear audience need can create overlap and dilute review.","caveat":"The right cadence depends on demand, resources, and topic freshness."},
  {"label":"Model B · Growth","position":"Use a consistent cadence, but do not optimise for volume alone.","answer":"Consistency helps a team build an editorial habit and cover customer questions. A schedule should be a planning constraint, not the success metric. Measure qualified visits, assisted conversions, and whether pages satisfy their intended task.","caveat":"A cadence is not evidence of quality or ranking improvement."},
  {"label":"Model C · Operations","position":"Choose a sustainable update-and-publish system.","answer":"Maintain a prioritised backlog, publish when a piece is ready, and periodically refresh pages that still serve users. A useful system includes briefs, review, internal links, and consolidation of obsolete material.","caveat":"Operational consistency matters more than a fixed daily target."},
 ]}
DEBATE = {"title":"Publishing frequency vs. editorial usefulness","question":CHAT["question"],"stages":[
 {"name":"Independent positions","turns":[{"speaker":"Model A","text":"A focused library of distinct, useful pages is preferable to daily posts that repeat existing coverage."},{"speaker":"Model B","text":"A consistent schedule can support coverage and team discipline, provided usefulness remains the quality gate."},{"speaker":"Model C","text":"The best approach is a sustainable backlog with publication and refresh decisions based on user need."}]},
 {"name":"Cross-examination","turns":[{"speaker":"Model A → Model B","text":"What evidence shows cadence itself improves outcomes, rather than simply making production predictable?"},{"speaker":"Model B → Model A","text":"How will a low-frequency strategy avoid missing new questions or leaving important topics uncovered?"},{"speaker":"Model C → All","text":"Can the team define a measurable quality gate and a review date for existing pages?"}]},
 {"name":"Rebuttal and revision","turns":[{"speaker":"Model B","text":"I agree cadence is not a ranking signal by itself. Consistency is useful only when it does not lower the quality threshold."},{"speaker":"Model A","text":"A narrow calendar can miss emerging needs. A backlog review should identify new topics and refresh opportunities."},{"speaker":"Model C","text":"The positions converge on a user-need-led process with a sustainable operating rhythm."}]},
 {"name":"Final positions","turns":[{"speaker":"Model A","text":"Publish when a distinct user need can be met well; consolidate overlap and refresh useful pages."},{"speaker":"Model B","text":"Maintain a realistic schedule, but never let the calendar override usefulness."},{"speaker":"Model C","text":"Use a prioritised backlog, quality review, and maintenance cycle; do not set daily volume as the goal."}]},
]}
JUDGEMENT = {
 "outcome":"Qualified consensus",
 "summary":"The strongest shared position is to optimise for user value and editorial quality, while keeping a sustainable publishing and maintenance process.",
 "positions":[
  {"label":"Position A","score":8.6,"note":"Strong quality principle; initially underplays discovery of new needs."},
  {"label":"Position B","score":8.2,"note":"Recognises operational consistency and clarifies cadence is not a ranking signal."},
  {"label":"Position C","score":9.1,"note":"Best operational synthesis: backlog, quality gate, and maintenance cycle."}],
 "rubric":[
  {"name":"Factual accuracy","weight":25,"score":8,"reason":"Avoids claiming daily publishing directly improves rankings; outcomes still require measurement."},
  {"name":"Evidence quality","weight":25,"score":7,"reason":"Plausible reasoning, but this example includes no independently checked studies or business data."},
  {"name":"Logical consistency","weight":20,"score":9,"reason":"Final positions distinguish production cadence from user value."},
  {"name":"Handling counterarguments","weight":15,"score":9,"reason":"Participants address missed topics and operational consistency."},
  {"name":"Completeness","weight":10,"score":9,"reason":"Covers publishing, maintenance, overlap, and measurement."},
  {"name":"Uncertainty transparency","weight":5,"score":9,"reason":"Acknowledges cadence depends on resources and audience needs."}],
 "minority_report":"A team in a rapidly changing niche may need a higher cadence for time-sensitive questions. That is context-dependent, not a universal rule.",
 "limitations":"Prewritten teaching example. Scores are illustrative, not produced by a live Judge model, and are not empirical truth."
}
EVIDENCE = [
 {"claim":"Publishing every day is not, by itself, proof of better content quality.","status":"Insufficient","detail":"Plausible editorial principle; no independent source check is included."},
 {"claim":"A consistent workflow can make planning and review easier.","status":"Supports","detail":"Operational inference in this example, not a quantified causal finding."},
 {"claim":"Daily publishing directly improves Google rankings.","status":"Unverified","detail":"No reliable source has been checked here. Do not present this as verified."},
 {"claim":"A page should be reviewed when its facts or user purpose may have changed.","status":"Supports","detail":"Illustrative editorial recommendation; local review is still required."},
]
WALKTHROUGH = [
 {"step":"1. Intake","detail":"Define a neutral question, context, objective, and constraints."},
 {"step":"2. Independent answers","detail":"Each participant receives the same question without seeing other answers."},
 {"step":"3. Claims and challenges","detail":"Extract testable claims and direct critiques at specific arguments."},
 {"step":"4. Rebuttal and revision","detail":"Participants respond to challenges and may qualify or correct positions."},
 {"step":"5. Evidence review","detail":"Track provenance and distinguish checked support from unverified material."},
 {"step":"6. Judge","detail":"A separate evaluator applies a weighted rubric and may return an inconclusive result."},
 {"step":"7. Synthesis","detail":"Preserve the best-supported answer, strongest objections, uncertainty, and minority view."},
]
