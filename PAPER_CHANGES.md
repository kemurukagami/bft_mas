# Changes to the paper in `Multi_Agent_Framework/`

Every edit made to the paper since its first version, line by line, with the final state of each file (DECISIONS.md DEC-78).

- **Original:** the folder as it was before the first edit, copied on 2026-10-17.
- **Final:** the folder on 2026-10-18.
- The edits were made for DEC-75 (the rewrite), DEC-76 (the checks and the literature review), DEC-77 (the message-flow charts), and DEC-79 (every newly cited work in one file, `_framework.bib`). This file covers the paper only: not the slides in `slides/` (DEC-82), and not the repository's own documents, whose edits are recorded in DECISIONS.md.
- Everything removed is shown, so the original can be rebuilt from this file: the script that wrote it rebuilt every original file from its final state and the changes below before writing.

## How to read a change

Each change names its file and its line numbers in the original and in the final file, then shows the original lines and the final lines exactly. Every line outside the changes is identical in both. The LaTeX sources hold one paragraph per line, so a line is often a whole paragraph.

Where a paragraph was edited rather than replaced (the two versions have at least 40% of their words in common), a word-level comparison follows: `[-text-]` was removed and `{+text+}` was added. The edited paragraph is compared with the paragraph it became, even when other paragraphs were inserted between. That comparison is wrapped for reading; the original and final blocks are not.

In the table, an edited line counts once as removed and once as added, as in `git diff`.

After a file's changes comes its final state, the whole file as it is now.

## Files

| File | Change | Lines, original → final | Changes | Lines removed | Lines added |
| --- | --- | --- | --- | --- | --- |
| `main.tex` | modified | 104 → 116 | 9 | 7 | 19 |
| `sec_abstract.tex` | modified | 3 → 9 | 1 | 1 | 7 |
| `sec_intro.tex` | modified | 19 → 24 | 8 | 9 | 14 |
| `sec_model.tex` | modified | 51 → 132 | 14 | 37 | 118 |
| `sec_planning.tex` | new | 0 → 92 | 1 | 0 | 92 |
| `sec_protocols.tex` | new | 0 → 153 | 1 | 0 | 153 |
| `fig_cft_flow.tex` | new | 0 → 156 | 1 | 0 | 156 |
| `fig_bft_flow.tex` | new | 0 → 180 | 1 | 0 | 180 |
| `sec_eval.tex` | modified | 20 → 129 | 7 | 14 | 123 |
| `sec_related.tex` | new | 0 → 16 | 1 | 0 | 16 |
| `sec_conc.tex` | modified | 2 → 20 | 2 | 1 | 19 |
| `_framework.bib` | new | 0 → 514 | 1 | 0 | 514 |
| `_system.bib` | modified | 4403 → 4276 | 13 | 127 | 0 |
| `_learning.bib` | modified | 1072 → 1015 | 6 | 57 | 0 |
| `gen_flows.py` | new | 0 → 167 | 1 | 0 | 167 |
| `main.pdf` | new (binary, 249,365 bytes) | – | 1 | – | – |
| `sec_problem.tex` | deleted | 44 → 0 | 1 | 44 | 0 |
| `sec-hybrid-framework.tex` | deleted | 43 → 0 | 1 | 43 | 0 |
| `sec-algorithm-sketch.tex` | deleted | 77 → 0 | 1 | 77 | 0 |

Unchanged: `_blockchain.bib`, `_misc.bib`, `_privacy.bib`, `notes.tex`, `old.tex`.

---

## `main.tex` (modified)

The preamble and the list of sections. The options of `xcolor` are passed before the class, which removes the option clash that stopped the original from building; `makecell` and TikZ's `arrows.meta` are added for the tables and the flow charts; new macros hold the notation of the current framework; the title is new; `sec_planning`, `sec_protocols` and `sec_related` replace `sec-hybrid-framework` and `sec-algorithm-sketch`, and `sec_problem` is merged into `sec_model`; the bibliography adds `_framework.bib`.

### `main.tex`, change 1 of 9

Final line 1 added, at the start of the original.

**Final**

```latex
\PassOptionsToPackage{table,dvipsnames}{xcolor}
```

### `main.tex`, change 2 of 9

Original lines 16–17 removed; nothing replaces them (between lines 16 and 17 of the final file).

**Original**

```latex
\usepackage[table]{xcolor}
\usepackage[dvipsnames]{xcolor}
```

### `main.tex`, change 3 of 9

Final line 28 added, after original line 28.

**Final**

```latex
\usepackage{makecell}
```

### `main.tex`, change 4 of 9

Final line 34 added, after original line 33.

**Final**

```latex
\usetikzlibrary{arrows.meta}
```

### `main.tex`, change 5 of 9

Final lines 64–74 added, after original line 62.

**Final**

```latex
% Notation of the current framework
\newcommand{\lat}{\mathrm{lat}}
\newcommand{\setup}{\mathit{setup}}
\newcommand{\Cplan}{\hat{C}}
\newcommand{\mdirect}{\textsf{direct}}
\newcommand{\mcft}{\textsf{CFT}}
\newcommand{\mbft}{\textsf{BFT}}
\newcommand{\Hsum}{H}
\newcommand{\Ssum}{S}
\newcommand{\elig}{E}

```

### `main.tex`, change 6 of 9

Original line 75 → final line 87.

**Original**

```latex
\title{A Trust-Aware, Multi-Objective Framework for Multi-Agent Systems}
```

**Final**

```latex
\title{A Trust-Aware Framework for Assigning Fault-Tolerant Committees of LLM Agents}
```

### `main.tex`, change 7 of 9

Original lines 90–92 → final lines 102–103.

**Original**

```latex
\input{sec_problem}
\input{sec-hybrid-framework}
\input{sec-algorithm-sketch}
```

**Final**

```latex
\input{sec_planning}
\input{sec_protocols}
```

### `main.tex`, change 8 of 9

Final line 105 added, after original line 93.

**Final**

```latex
\input{sec_related}
```

### `main.tex`, change 9 of 9

Original line 100 → final line 112.

**Original**

```latex
\bibliography{_blockchain,_system,_privacy,_learning,_misc}
```

**Final**

```latex
\bibliography{_blockchain,_system,_privacy,_learning,_misc,_framework}
```

### Final state of `main.tex`

```latex
\PassOptionsToPackage{table,dvipsnames}{xcolor}
\documentclass[sigconf,nonacm]{acmart}
\settopmatter{printacmref=false}
\renewcommand\footnotetextcopyrightpermission[1]{}
\pagestyle{plain}
\usepackage{savesym}
\usepackage[T1]{fontenc}
\restoresymbol{TXF}{iint}
\usepackage{amsfonts}
\usepackage{amsmath}
%\usepackage{amssymb}
\usepackage{amsthm}
\usepackage{textcomp}
\usepackage{bbding}
\usepackage{xspace}
\usepackage{pifont}
\usepackage[normalem]{ulem}
\usepackage{hyphenat}
\usepackage{algorithm}
\usepackage{algpseudocode}
\usepackage{mathtools}
\usepackage{enumitem}
\usepackage{multirow}
\usepackage{caption}
\usepackage{subcaption}
%\usepackage[margin=1in]{geometry}
\usepackage{booktabs}
\usepackage{makecell}
\usepackage{array}
\usepackage{tabularx}
\usepackage{xcolor}
%\usepackage[colorlinks=true,linkcolor=blue!50!black,citecolor=blue!50!black,urlcolor=blue!50!black]{hyperref}
\usepackage{tikz}
\usetikzlibrary{arrows.meta}
\usepackage{pgfplots}
%\usetikzlibrary{patterns}
%\usetikzlibrary{positioning}
\settopmatter{printfolios=true}
\setlist{nosep}
\pgfplotsset{compat=1.15}
\emergencystretch=2.5em




\newcommand{\Skill}{\mathrm{Skill}}
\newcommand{\Res}{\mathrm{Res}}
\newcommand{\Cost}{\mathrm{Cost}}
\newcommand{\Loc}{\mathrm{Loc}}
\newcommand{\FaultClass}{\mathrm{FaultClass}}
\newcommand{\Capacity}{\mathrm{Cap}}
\newcommand{\Rel}{\mathrm{Rel}}
\newcommand{\Deadline}{\mathrm{Deadline}}
\newcommand{\Budget}{\mathrm{Budget}}
\newcommand{\TrustReq}{\mathrm{TrustReq}}
\newcommand{\Lat}{\mathrm{Lat}}
\newcommand{\LatDispatch}{\mathrm{Lat}_{\mathrm{dispatch}}}
\newcommand{\LatCompute}{\mathrm{Lat}_{\mathrm{compute}}}
\newcommand{\LatAgree}{\mathrm{Lat}_{\mathrm{agree}}}
\newcommand{\Overhead}{\mathrm{Overhead}_{\mathrm{comm}}}
\newcommand{\Throughput}{\mathrm{Throughput}}
\newcommand{\group}{\mathcal{G}}

% Notation of the current framework
\newcommand{\lat}{\mathrm{lat}}
\newcommand{\setup}{\mathit{setup}}
\newcommand{\Cplan}{\hat{C}}
\newcommand{\mdirect}{\textsf{direct}}
\newcommand{\mcft}{\textsf{CFT}}
\newcommand{\mbft}{\textsf{BFT}}
\newcommand{\Hsum}{H}
\newcommand{\Ssum}{S}
\newcommand{\elig}{E}

\newcommand{\sys}{{system}\xspace}


\newcommand{\mj}{\todo[inline,author=Mohammad, color=cyan]}



\setcopyright{none}



\begin{document}
\title{A Trust-Aware Framework for Assigning Fault-Tolerant Committees of LLM Agents}

\author{}
\affiliation{%
  \institution{}
  \country{}
}
\email{}

\fancyhead{}

\input{sec_abstract}
\maketitle
\input{sec_intro}
\input{sec_model}
\input{sec_planning}
\input{sec_protocols}
\input{sec_eval}
\input{sec_related}
\input{sec_conc}


\balance

\bibliographystyle{ACM-Reference-Format}
\bibliography{_blockchain,_system,_privacy,_learning,_misc,_framework}


\end{document}
\endinput
```

---

## `sec_abstract.tex` (modified)

The abstract was empty. It now states the problem, the planning algorithms, the two protocols, and the results.

### `sec_abstract.tex`, change 1 of 1

Original line 2 → final lines 2–8.

**Original**

```latex
    
```

**Final**

```latex
Pools of large language model (LLM) agents increasingly serve many clients at once. The tasks they receive differ in the skills they need, in their budgets and deadlines, and in how much the client must be protected against an agent that crashes or returns a wrong answer. We present a framework that plans a batch of such tasks onto a heterogeneous, geographically distributed pool of agents. Each task is served by one agent, by a crash-tolerant committee of $2f{+}1$ agents, or by a Byzantine-tolerant committee of $3f{+}1$ agents, as the task allows. A committee is priced by its members' compute and by the messages of its agreement protocol over a table of inter-region links. The planner chooses one committee per task, within every task's budget and deadline and every agent's capacity, at minimum total cost.

We show that this batch problem is strongly NP-hard, but that once a committee's leader is fixed, its cost splits into one term per member. This gives an exact polynomial-time search for each task's cheapest committee, and a small candidate pool over which an integer program chooses the batch plan. A lexicographic rule makes the returned plan unique among the optima, and an independent validator checks every plan.

Correct LLM agents rarely produce identical outputs, so classical replication cannot decide among them. We therefore give two agreement protocols for LLM committees. In the crash-tolerant protocol, one member proposes an answer, the others check it and, if they disagree, write their own versions, which the committee ranks; replacing a crashed leader can never deliver a second, different answer. In the Byzantine-tolerant protocol, members rank one another's outputs and agree, through PBFT, on a bundle of signed rankings; the upper median of each output's places decides the answer, and a primary that equivocates is exposed by signed proof.

In simulation, the bounded search finds each task's cheapest committee in every one of more than 1,800 checks against exhaustive search, and plans 5,000 agents and 100 tasks in 9 to 11 seconds on 12 regions. The Byzantine-tolerant protocol decides 494 of 500 runs of a committee whose members word every answer differently, a case in which counting identical outputs fails every time.
```

### Final state of `sec_abstract.tex`

```latex
\begin{abstract}
Pools of large language model (LLM) agents increasingly serve many clients at once. The tasks they receive differ in the skills they need, in their budgets and deadlines, and in how much the client must be protected against an agent that crashes or returns a wrong answer. We present a framework that plans a batch of such tasks onto a heterogeneous, geographically distributed pool of agents. Each task is served by one agent, by a crash-tolerant committee of $2f{+}1$ agents, or by a Byzantine-tolerant committee of $3f{+}1$ agents, as the task allows. A committee is priced by its members' compute and by the messages of its agreement protocol over a table of inter-region links. The planner chooses one committee per task, within every task's budget and deadline and every agent's capacity, at minimum total cost.

We show that this batch problem is strongly NP-hard, but that once a committee's leader is fixed, its cost splits into one term per member. This gives an exact polynomial-time search for each task's cheapest committee, and a small candidate pool over which an integer program chooses the batch plan. A lexicographic rule makes the returned plan unique among the optima, and an independent validator checks every plan.

Correct LLM agents rarely produce identical outputs, so classical replication cannot decide among them. We therefore give two agreement protocols for LLM committees. In the crash-tolerant protocol, one member proposes an answer, the others check it and, if they disagree, write their own versions, which the committee ranks; replacing a crashed leader can never deliver a second, different answer. In the Byzantine-tolerant protocol, members rank one another's outputs and agree, through PBFT, on a bundle of signed rankings; the upper median of each output's places decides the answer, and a primary that equivocates is exposed by signed proof.

In simulation, the bounded search finds each task's cheapest committee in every one of more than 1,800 checks against exhaustive search, and plans 5,000 agents and 100 tasks in 9 to 11 seconds on 12 regions. The Byzantine-tolerant protocol decides 494 of 500 runs of a committee whose members word every answer differently, a case in which counting identical outputs fails every time.
\end{abstract}
```

---

## `sec_intro.tex` (modified)

Rewritten around the task-to-committee assignment problem. The opening paragraphs keep the original's subject in shorter form; new paragraphs explain why fault tolerance has a price that depends on location, why correct LLM outputs differ, how the work sits between resource allocation and team formation, and list the approach and the contributions.

### `sec_intro.tex`, change 1 of 8

Original line 4 → final line 4.

**Original**

```latex
Large language models (LLMs) have rapidly evolved from single-turn text generators into autonomous \emph{agents} capable of planning, invoking tools, and carrying out long-horizon tasks, and this shift has in turn driven a wave of interest in \emph{multi-agent systems} (MAS) built from many such agents working together. Frameworks such as AutoGen~\cite{wu2023autogen}, CAMEL~\cite{li2023camel}, and MetaGPT~\cite{hong2024metagpt} show that structuring a problem as a conversation, negotiation, or role-play among several specialized LLM agents can outperform a single monolithic agent on complex reasoning, coding, and planning tasks, and multi-agent debate has been shown to improve factuality and reasoning quality by having agents critique and refine one another's answers~\cite{du2024improving}. This space currently observes a rapidly expanding ecosystem of agent roles, communication protocols, and orchestration patterns~\cite{wang2024survey,guo2024large}. As such systems move from research demonstrations toward production deployments, e.g., customer support, software engineering, scientific discovery, autonomous operations, they increasingly take the form of a standing \emph{pool} of agents that serves a continuous stream of tasks submitted by many clients, rather than a single fixed pipeline instantiated anew for each problem.
```

**Final**

```latex
Large language models (LLMs) have evolved from single-turn text generators into autonomous \emph{agents} that plan, invoke tools, and carry out long-horizon tasks. This shift has driven a wave of interest in \emph{multi-agent systems} built from many such agents. Frameworks such as AutoGen~\cite{wu2023autogen}, CAMEL~\cite{li2023camel}, and MetaGPT~\cite{hong2024metagpt} show that structuring a problem as a conversation, negotiation, or role-play among specialized agents can outperform a single agent on reasoning, coding, and planning tasks. Multi-agent debate improves factuality and reasoning by having agents critique one another's answers~\cite{du2024improving}, and the space of agent roles, communication patterns, and orchestration schemes keeps expanding~\cite{wang2024survey,guo2024large}. As these systems move into production, they increasingly take the form of a standing \emph{pool} of agents that serves tasks from many clients, rather than a pipeline built anew for each problem.
```

**Word-level comparison**

Original line 4 → final line 4 (80% of words in common):

```text
Large language models (LLMs) have[- rapidly-] evolved from single-turn text generators into autonomous
\emph{agents} [-capable of planning, invoking-]{+that plan, invoke+} tools, and [-carrying-]{+carry+} out
long-horizon tasks[-, and this-]{+. This+} shift has[- in turn-] driven a wave of interest in
\emph{multi-agent systems} [-(MAS) -]built from many such agents[- working together-]. Frameworks such as
AutoGen~\cite{wu2023autogen}, CAMEL~\cite{li2023camel}, and MetaGPT~\cite{hong2024metagpt} show that
structuring a problem as a conversation, negotiation, or role-play among [-several -]specialized[- LLM-]
agents can outperform a single [-monolithic -]agent on[- complex-] reasoning, coding, and planning tasks[-,
and multi-]{+. Multi+}-agent debate [-has been shown to improve-]{+improves+} factuality and reasoning[-
quality-] by having agents critique[- and refine-] one another's answers~\cite{du2024improving}[-. This-]{+,
and the+} space[- currently observes a rapidly expanding ecosystem-] of agent roles, communication
[-protocols-]{+patterns+}, and orchestration [-patterns-]{+schemes keeps
expanding+}~\cite{wang2024survey,guo2024large}. As [-such-]{+these+} systems move [-from research
demonstrations toward-]{+into+} production[- deployments, e.g., customer support, software engineering,
scientific discovery, autonomous operations-], they increasingly take the form of a standing \emph{pool} of
agents that serves [-a continuous stream of -]tasks [-submitted by-]{+from+} many clients, rather than a
[-single fixed -]pipeline [-instantiated-]{+built+} anew for each problem.
```

### `sec_intro.tex`, change 2 of 8

Original line 6 → final line 6.

**Original**

```latex
This shift raises a question that is central to operating such a system at scale, yet only partially addressed by the multi-agent literature: \emph{given a pool of available agents and a stream of incoming client tasks, which agent, or set of agents, should be assigned to which task?} We refer to this as the \textbf{task-to-agent assignment problem}, and it is the central problem this paper addresses. Framed this way, the question resembles a classical resource-allocation or scheduling problem; as we argue next, however, the specific combination of properties present in LLM-agent pools makes it a distinct and, in several respects, harder problem than existing formulations from either the multi-agent-systems or cloud-computing studies capture on their own.
```

**Final**

```latex
Operating such a pool raises a question that the multi-agent literature addresses only in part: \emph{given a pool of agents and a batch of client tasks, which agent, or which set of agents, should serve each task?} We call this the \textbf{task-to-committee assignment problem}. Both sides of the match are heterogeneous. Agents differ in their \emph{skills} (a coding agent is no substitute for a legal-research agent), in the \emph{price} and \emph{response time} of a request, which depend on the model, the hardware, and the provider, in how many tasks they can serve at once, and in their \emph{location}, which sets the latency and the price of every message they exchange. Tasks state their required skills, a budget, and a deadline. They also differ in \emph{criticality}. A low-stakes task can be served by a single agent. A moderately important one needs protection against an agent that crashes or never answers, which a crash-fault-tolerant (CFT) committee of $2f{+}1$ agents provides~\cite{lamport1998part,ongaro2014search}. A critical task, such as a medical, legal, or financial judgment, must be protected even against agents that return arbitrary answers, whether through hallucination~\cite{ji2023survey} or malice. That calls for a Byzantine-fault-tolerant (BFT) committee of $3f{+}1$ agents~\cite{castro1999practical,lamport1982byzantine}.
```

### `sec_intro.tex`, change 3 of 8

Original line 8 → final line 8.

**Original**

```latex
The difficulty stems from heterogeneity on both sides of the match. On the agent side, individual agents differ in the \emph{skills} they possess (a coding agent is not a substitute for a legal-research agent), in the \emph{computational and network resources} available to them, in the \emph{cost} of invoking them (LLM inference is typically billed per input/output token, so cost varies with model size, provider, and prompt length), in their \emph{capacity}, i.e., how many tasks they can serve concurrently before queueing delay grows, and in their \emph{physical or network location}, which determines the latency a given client experiences when routed to them. On the task side, a client's request specifies its own required skills, a resource demand, a monetary budget, and a deadline, but it also carries a \emph{criticality} level that the multi-agent-systems literature has so far treated only implicitly. A mission-critical task (e.g., a medical, legal, or financial decision) requires the client to trust that the returned answer is correct even if some agent hallucinates~\cite{ji2023survey} or otherwise misbehaves; this is exactly the setting Byzantine fault tolerance (BFT) was designed for, and it requires the system to run a BFT agreement protocol~\cite{castro1999practical,yin2019hotstuff} across at least $3f+1$ agents to tolerate $f$ arbitrarily faulty responses. A moderately important task may only need protection against an agent crashing or omitting a response, sufficient for a crash-fault-tolerant (CFT) protocol~\cite{lamport1998part,ongaro2014search} run across $2f+1$ agents, while a low-priority task can be served adequately by a single agent's response. Recent work has begun to recognize this need for redundancy and consensus specifically in LLM-based systems: majority-voting ensembles that adapt classical crash-fault quorum theory to LLM inference~\cite{patel2026sixsigma}, decentralized Byzantine-robust consensus protocols tailored to LLM agents' own reflective and confidence signals~\cite{zheng2026rethinking,lee2026robust}, and auction-style mechanisms for routing individual reasoning steps to the most capable and cost-effective agent~\cite{zhou2026agora}. What none of these approaches do, however, is treat the choice of \emph{how many} agents to use and \emph{which specific} agents to select, jointly with their skills, cost, capacity, and network placement relative to the client, as a first-class scheduling decision made per task, across a large heterogeneous pool serving many concurrent clients with individually varying criticality, deadlines, and budgets. That is the gap this paper targets.
```

**Final**

```latex
Fault tolerance has a price that depends on where the agents are. A committee runs an agreement protocol, and every message of that protocol crosses a link whose latency and price depend on the regions it connects. A crash-tolerant protocol with a leader sends most of its messages between the leader and each other member. A Byzantine-tolerant protocol in the style of PBFT exchanges messages between every pair of members. The cheapest committee therefore depends on the agents' quotes, on their locations relative to one another, to the orchestrator, and to the client, and on the protocol's message pattern. A planner that chooses agents one at a time cannot see this cost. A planner that enumerates committees faces $\binom{N}{2f+1}$ or $\binom{N}{3f+1}$ choices per task with $N$ eligible agents.
```

### `sec_intro.tex`, change 4 of 8

Original line 10 → final lines 10–12.

**Original**

```latex
Two established bodies of work come close to this problem. Cloud and edge resource-allocation research has long studied how to place computational work onto heterogeneous, capacity-constrained servers to jointly optimize latency, cost, and throughput, from cluster schedulers deployed at hyperscale, such as Google's Borg~\cite{verma2015borg}, to the offloading and placement for mobile edge computing~\cite{mao2017survey}. This line of work provides mature multi-objective placement machinery, but it treats a server's reliability as a binary, low-level property (a machine is up or it is down) rather than as a tunable, protocol-level design choice tied to the value of what is being computed, has no notion of matching heterogeneous, natural-language-described \emph{skills}, and no notion of assembling a redundant \emph{group} of workers whose outputs must be reconciled through a consensus protocol. Multi-agent-systems and multi-robot research, on the other hand, has long studied \emph{task allocation} and \emph{coalition} or \emph{team formation}, e.g., formal taxonomies of how tasks are matched to single or multiple robots~\cite{gerkey2004formal}, methods for forming agent coalitions that jointly satisfy a task's resource requirements~\cite{shehory1998methods}, and algorithms for assembling a minimum-cost team of specialists that jointly covers a required skill set~\cite{lappas2009finding}, a combinatorial problem closely related to the classical generalized assignment problem~\cite{oncan2007survey}. Such studies, while considering heterogeneous skills and forming multi-agent teams, are not designed with adversarial or hallucinating team members in mind, and so have no analog of quorum sizing, Byzantine agreement, or a criticality-dependent choice between serving a task with one agent, a crash-tolerant group, or a Byzantine-tolerant group. Bridging these two lines of work, bringing the trust and consensus dimension from distributed systems into the skill- and cost-aware, multi-objective matching machinery of cloud scheduling and team formation, is precisely the new challenge that LLM-agent pools introduce, and it is what the framework in this paper plans to address.
```

**Final**

```latex
A second difficulty is specific to LLM committees. Classical replication assumes deterministic replicas: correct replicas produce identical outputs, and a quorum of identical outputs is the decision~\cite{schneider1990implementing}. Correct LLM agents, especially different models, rarely produce identical outputs. One answers \texttt{1/4}, another \texttt{0.25}, a third \texttt{2/8}; two correct programs differ in their text; two summaries never match. Counting identical outputs then fails to decide, and normalizing outputs into comparable keys works only for tasks that have a single canonical answer. Recent work adapts consensus ideas to LLM agents through weighted votes, evaluators' scores, debate, or blockchains~\cite{luo2025weighted,zheng2026rethinking,jo2025byzantine,lee2026robust,chen2024blockagents,patel2026sixsigma,ruan2025reaching}, and other studies find that LLM agents prompted to run a consensus protocol themselves often fail to agree~\cite{berdoz2026can,anand2026resilient}. Most of these designs assume a trusted aggregator or reliable broadcast, give no agreement guarantee when the coordinating agent is faulty, or do not account for what the protocol costs. Work on LLM routing, for its part, chooses which model serves a query, or a batch of queries, under cost and capacity limits~\cite{chen2023frugalgpt,ong2025routellm,markovic2026robust}, but serves each query with one model and no agreement. Closest to our planning question, He and Yu formulate the choice of a committee of LLM validators as a Pareto problem over latency, cost, and calibrated failure budgets, solved for one workload by enumerating committees~\cite{he2026honest}. To our knowledge, no prior work chooses, per task and across a batch of tasks that share agents, the protocol, the committee size, and the members, with prices derived from the protocol's messages, against each task's budget and deadline.

Two established bodies of work come close to this problem. Cloud and edge resource allocation places work on heterogeneous, capacity-constrained servers to optimize latency and cost, from cluster schedulers at hyperscale~\cite{verma2015borg,mao2019learning} to offloading in mobile edge computing~\cite{mao2017survey}. It treats reliability as a property of a machine rather than as a protocol chosen per task, and it has no notion of a redundant group of workers whose outputs must be reconciled. Multi-agent and multi-robot research studies task allocation and team formation~\cite{gerkey2004formal,shehory1998methods,lappas2009finding}, problems related to the generalized assignment problem~\cite{oncan2007survey}. It forms teams whose members' skills cover a task, and some of it makes teams robust to members that fail~\cite{porter2008fault,malencia2021fair}. It does not reconcile members' outputs by an agreement protocol, and so has no analog of quorum sizing or Byzantine agreement. This paper brings the agreement protocols of distributed systems into the cost-aware assignment machinery of scheduling and team formation.
```

**Word-level comparison**

Original line 10 → final line 12 (46% of words in common):

```text
Two established bodies of work come close to this problem. Cloud and edge resource[---]{+ +}allocation
[-research has long studied how to place computational-]{+places+} work [-onto-]{+on+} heterogeneous,
capacity-constrained servers to [-jointly -]optimize latency[-, cost, and throughput-]{+ and cost+}, from
cluster schedulers [-deployed -]at hyperscale[-, such as Google's Borg-]~\cite{verma2015borg[-}, to the
-]{+,mao2019learning} to +}offloading [-and placement for-]{+in+} mobile edge computing~\cite{mao2017survey}.
[-This line of work provides mature multi-objective placement machinery, but it-]{+It+} treats[- a server's-]
reliability as a [-binary, low-level -]property [-(-]{+of +}a machine[- is up or it is down)-] rather than as
a [-tunable, protocol-level design choice tied to the value of what is being computed,-]{+protocol chosen per
task, and it+} has no notion of [-matching heterogeneous, natural-language-described \emph{skills}, and no
notion of assembling -]a redundant [-\emph{-]group[-}-] of workers whose outputs must be reconciled[- through
a consensus protocol-]. Multi-agent[--systems-] and multi-robot research[-, on the other hand, has long
studied \emph{-]{+ studies +}task allocation[-} and \emph{coalition} or \emph{-]{+ and +}team formation[-},
e.g., formal taxonomies of how tasks are matched to single or multiple robots-]~\cite{gerkey2004formal[-},
methods for forming agent coalitions that jointly satisfy a task's resource
requirements~\cite{-]{+,+}shehory1998methods[-}, and algorithms for assembling a minimum-cost team of
specialists that jointly covers a required skill set~\cite{-]{+,+}lappas2009finding}, [-a combinatorial
problem closely-]{+problems+} related to the[- classical-] generalized assignment
problem~\cite{oncan2007survey}. [-Such studies, while considering heterogeneous-]{+It forms teams whose
members'+} skills [-and forming multi-agent-]{+cover a task, and some of it makes+} teams[-, are not designed
with adversarial or hallucinating team-]{+ robust to members that
fail~\cite{porter2008fault,malencia2021fair}. It does not reconcile+} members[- in mind-]{+' outputs by an
agreement protocol+}, and so [-have-]{+has+} no analog of quorum sizing[-,-]{+ or+} Byzantine agreement[-, or
a criticality-dependent choice between serving a task with one agent, a crash-tolerant group, or a
Byzantine-tolerant group. Bridging these two lines of work, bringing the trust and consensus dimension
from-]{+. This paper brings the agreement protocols of+} distributed systems into the [-skill- and
-]cost-aware[-, multi-objective matching-]{+ assignment+} machinery of[- cloud-] scheduling and team
formation[-, is precisely the new challenge that LLM-agent pools introduce, and it is what the framework in
this paper plans to address-].
```

### `sec_intro.tex`, change 5 of 8

Original line 12 → final line 14.

**Original**

```latex
We address this problem with a model that treats trust as a discrete, per-task requirement, which determines the minimum size and composition of the agent group assigned to a task, alongside the skill, cost, deadline, and location constraints inherited from the resource-allocation literature. Because an exact, global optimization over which agents to place on every job is computationally intractable at deployment scale, it nests a team-formation problem inside a generalized assignment problem, both already NP-hard~\cite{oncan2007survey}, and because tasks arrive online rather than in a known batch, we decompose the solution into two complementary regimes. An \emph{offline} phase periodically pre-computes, for each combination of required skill set, trust level, and geographic region, a small library of good candidate agent groups using combinatorial optimization. An \emph{online} phase then, for each arriving task, filters this library to the groups that are currently feasible and admits, scores, and dispatches the task to the best-scoring one under a joint latency-cost-throughput objective, while continuously updating its estimates of each agent's reliability, latency, and cost from observed outcomes. Concretely, this paper makes the following contributions:
```

**Final**

```latex
\paragraph{Approach.} A trusted orchestrator plans a batch of tasks at a known planning time. Every party is mapped to a geographic region, and a link table gives the price and latency of a message between any two regions. For every task the planner considers committees in the modes the task allows, prices each committee by its members' quotes and by its protocol's messages, and selects one committee per task by an integer program. The program is exact over the candidates it is given. The structure of the protocols' costs makes the candidates few: once the leader is fixed, each member contributes a cost term that depends only on its own quote and region. This yields an exact search for each task's cheapest committee and a bounded candidate pool for batches far too large to enumerate. The committees then run agreement protocols designed for members whose correct outputs differ. Where the work a protocol does depends on what happens during the run, such as an extra round or a change of leader, the framework budgets the worst case.
```

### `sec_intro.tex`, change 6 of 8

Final line 16 added, after original line 13.

**Final**

```latex
\paragraph{Contributions.}
```

### `sec_intro.tex`, change 7 of 8

Original lines 15–18 → final lines 18–21.

**Original**

```latex
  \item A formal system model that jointly captures agent skills, per-task cost, capacity, and location, and client-side skill, budget, deadline, and criticality requirements.
  \item A trust-domain formulation that ties task criticality to quorum size and consensus protocol (trusted, CFT, or BFT), together with an explicit accounting of the resulting message-complexity, round-trip, and cost overhead.
  \item A formal statement of the resulting task-to-agent-group assignment problem, including its feasibility constraints, a scalarized and a Pareto/constrained objective over latency, cost, and throughput, and a complexity argument situating it relative to the generalized assignment and team-formation problems above.
  \item A three-layer hybrid algorithm: offline candidate-group synthesis, online admission control and matching, and continuous online learning of agent reliability and cost, that makes the problem tractable at deployment scale, together with an evaluation plan for validating it.
```

**Final**

```latex
  \item \textbf{A model and a problem} (\S\ref{sec:model}). Tasks choose among direct, crash-tolerant, and Byzantine-tolerant service. Every member must be able to do the whole task alone, and communication prices are derived from protocol message patterns over region tables. We state the batch problem as a binary program and show that it is strongly NP-hard.
  \item \textbf{Assignment algorithms} (\S\ref{sec:planning}). A leader-fixed decomposition of committee cost, with a primary-centric bound for all-to-all protocols, gives an exact polynomial-time search for a task's cheapest committee, including under binding deadlines. On top of it we build a bounded batch search that combines per-task optima, a greedy plan, and an integer program over the pooled candidates, a deterministic choice among equal-cost optima, and a method that derives regions and link tables from agents' locations with stated latency guarantees.
  \item \textbf{Agreement protocols for LLM committees} (\S\ref{sec:protocols}). A crash-tolerant protocol, \emph{propose, amend, rate}: one member runs the task, the others check it, and disagreement is settled by ranking rewritten versions. Answers are stored at a majority before release, so that a replaced leader never causes a second answer. A Byzantine-tolerant protocol, \emph{rank, then agree}: members rank all outputs, PBFT decides a bundle of signed rankings, the upper median of places gives the result, and signed headers in the prepare messages expose a primary that equivocates. For both protocols we state their guarantees and express their normal-case and worst-case costs in the planner's terms.
  \item \textbf{Evaluation} (\S\ref{sec:eval}) in a discrete-event simulator. We measure plan quality against exact optima, planning time up to 5,000 agents, regions derived from locations, deadline behavior under random response times, and the Byzantine protocol under adversarial schedules and differently worded answers.
```

### `sec_intro.tex`, change 8 of 8

Final lines 23–24 added, after original line 19.

**Final**

```latex

Section~\ref{sec:related} discusses related work, and \S\ref{sec:conc} discusses limitations and future work, then concludes.
```

### Final state of `sec_intro.tex`

```latex
\section{Introduction}
\label{sec:intro}

Large language models (LLMs) have evolved from single-turn text generators into autonomous \emph{agents} that plan, invoke tools, and carry out long-horizon tasks. This shift has driven a wave of interest in \emph{multi-agent systems} built from many such agents. Frameworks such as AutoGen~\cite{wu2023autogen}, CAMEL~\cite{li2023camel}, and MetaGPT~\cite{hong2024metagpt} show that structuring a problem as a conversation, negotiation, or role-play among specialized agents can outperform a single agent on reasoning, coding, and planning tasks. Multi-agent debate improves factuality and reasoning by having agents critique one another's answers~\cite{du2024improving}, and the space of agent roles, communication patterns, and orchestration schemes keeps expanding~\cite{wang2024survey,guo2024large}. As these systems move into production, they increasingly take the form of a standing \emph{pool} of agents that serves tasks from many clients, rather than a pipeline built anew for each problem.

Operating such a pool raises a question that the multi-agent literature addresses only in part: \emph{given a pool of agents and a batch of client tasks, which agent, or which set of agents, should serve each task?} We call this the \textbf{task-to-committee assignment problem}. Both sides of the match are heterogeneous. Agents differ in their \emph{skills} (a coding agent is no substitute for a legal-research agent), in the \emph{price} and \emph{response time} of a request, which depend on the model, the hardware, and the provider, in how many tasks they can serve at once, and in their \emph{location}, which sets the latency and the price of every message they exchange. Tasks state their required skills, a budget, and a deadline. They also differ in \emph{criticality}. A low-stakes task can be served by a single agent. A moderately important one needs protection against an agent that crashes or never answers, which a crash-fault-tolerant (CFT) committee of $2f{+}1$ agents provides~\cite{lamport1998part,ongaro2014search}. A critical task, such as a medical, legal, or financial judgment, must be protected even against agents that return arbitrary answers, whether through hallucination~\cite{ji2023survey} or malice. That calls for a Byzantine-fault-tolerant (BFT) committee of $3f{+}1$ agents~\cite{castro1999practical,lamport1982byzantine}.

Fault tolerance has a price that depends on where the agents are. A committee runs an agreement protocol, and every message of that protocol crosses a link whose latency and price depend on the regions it connects. A crash-tolerant protocol with a leader sends most of its messages between the leader and each other member. A Byzantine-tolerant protocol in the style of PBFT exchanges messages between every pair of members. The cheapest committee therefore depends on the agents' quotes, on their locations relative to one another, to the orchestrator, and to the client, and on the protocol's message pattern. A planner that chooses agents one at a time cannot see this cost. A planner that enumerates committees faces $\binom{N}{2f+1}$ or $\binom{N}{3f+1}$ choices per task with $N$ eligible agents.

A second difficulty is specific to LLM committees. Classical replication assumes deterministic replicas: correct replicas produce identical outputs, and a quorum of identical outputs is the decision~\cite{schneider1990implementing}. Correct LLM agents, especially different models, rarely produce identical outputs. One answers \texttt{1/4}, another \texttt{0.25}, a third \texttt{2/8}; two correct programs differ in their text; two summaries never match. Counting identical outputs then fails to decide, and normalizing outputs into comparable keys works only for tasks that have a single canonical answer. Recent work adapts consensus ideas to LLM agents through weighted votes, evaluators' scores, debate, or blockchains~\cite{luo2025weighted,zheng2026rethinking,jo2025byzantine,lee2026robust,chen2024blockagents,patel2026sixsigma,ruan2025reaching}, and other studies find that LLM agents prompted to run a consensus protocol themselves often fail to agree~\cite{berdoz2026can,anand2026resilient}. Most of these designs assume a trusted aggregator or reliable broadcast, give no agreement guarantee when the coordinating agent is faulty, or do not account for what the protocol costs. Work on LLM routing, for its part, chooses which model serves a query, or a batch of queries, under cost and capacity limits~\cite{chen2023frugalgpt,ong2025routellm,markovic2026robust}, but serves each query with one model and no agreement. Closest to our planning question, He and Yu formulate the choice of a committee of LLM validators as a Pareto problem over latency, cost, and calibrated failure budgets, solved for one workload by enumerating committees~\cite{he2026honest}. To our knowledge, no prior work chooses, per task and across a batch of tasks that share agents, the protocol, the committee size, and the members, with prices derived from the protocol's messages, against each task's budget and deadline.

Two established bodies of work come close to this problem. Cloud and edge resource allocation places work on heterogeneous, capacity-constrained servers to optimize latency and cost, from cluster schedulers at hyperscale~\cite{verma2015borg,mao2019learning} to offloading in mobile edge computing~\cite{mao2017survey}. It treats reliability as a property of a machine rather than as a protocol chosen per task, and it has no notion of a redundant group of workers whose outputs must be reconciled. Multi-agent and multi-robot research studies task allocation and team formation~\cite{gerkey2004formal,shehory1998methods,lappas2009finding}, problems related to the generalized assignment problem~\cite{oncan2007survey}. It forms teams whose members' skills cover a task, and some of it makes teams robust to members that fail~\cite{porter2008fault,malencia2021fair}. It does not reconcile members' outputs by an agreement protocol, and so has no analog of quorum sizing or Byzantine agreement. This paper brings the agreement protocols of distributed systems into the cost-aware assignment machinery of scheduling and team formation.

\paragraph{Approach.} A trusted orchestrator plans a batch of tasks at a known planning time. Every party is mapped to a geographic region, and a link table gives the price and latency of a message between any two regions. For every task the planner considers committees in the modes the task allows, prices each committee by its members' quotes and by its protocol's messages, and selects one committee per task by an integer program. The program is exact over the candidates it is given. The structure of the protocols' costs makes the candidates few: once the leader is fixed, each member contributes a cost term that depends only on its own quote and region. This yields an exact search for each task's cheapest committee and a bounded candidate pool for batches far too large to enumerate. The committees then run agreement protocols designed for members whose correct outputs differ. Where the work a protocol does depends on what happens during the run, such as an extra round or a change of leader, the framework budgets the worst case.

\paragraph{Contributions.}
\begin{itemize}
  \item \textbf{A model and a problem} (\S\ref{sec:model}). Tasks choose among direct, crash-tolerant, and Byzantine-tolerant service. Every member must be able to do the whole task alone, and communication prices are derived from protocol message patterns over region tables. We state the batch problem as a binary program and show that it is strongly NP-hard.
  \item \textbf{Assignment algorithms} (\S\ref{sec:planning}). A leader-fixed decomposition of committee cost, with a primary-centric bound for all-to-all protocols, gives an exact polynomial-time search for a task's cheapest committee, including under binding deadlines. On top of it we build a bounded batch search that combines per-task optima, a greedy plan, and an integer program over the pooled candidates, a deterministic choice among equal-cost optima, and a method that derives regions and link tables from agents' locations with stated latency guarantees.
  \item \textbf{Agreement protocols for LLM committees} (\S\ref{sec:protocols}). A crash-tolerant protocol, \emph{propose, amend, rate}: one member runs the task, the others check it, and disagreement is settled by ranking rewritten versions. Answers are stored at a majority before release, so that a replaced leader never causes a second answer. A Byzantine-tolerant protocol, \emph{rank, then agree}: members rank all outputs, PBFT decides a bundle of signed rankings, the upper median of places gives the result, and signed headers in the prepare messages expose a primary that equivocates. For both protocols we state their guarantees and express their normal-case and worst-case costs in the planner's terms.
  \item \textbf{Evaluation} (\S\ref{sec:eval}) in a discrete-event simulator. We measure plan quality against exact optima, planning time up to 5,000 agents, regions derived from locations, deadline behavior under random response times, and the Byzantine protocol under adversarial schedules and differently worded answers.
\end{itemize}

Section~\ref{sec:related} discusses related work, and \S\ref{sec:conc} discusses limitations and future work, then concludes.
```

---

## `sec_model.tex` (modified)

Rewritten, then merged with the planning problem (DEC-87) into one section, "System Model and Planning Problem": locations, regions, and links; agents and their quotes (with the equations of a quote, DEC-80); tasks; modes, committees, and leaders; the fault and trust model; cost and latency estimates in a form any protocol fills in (DEC-84 to DEC-86); and the planning problem: the candidate, the integer program, the tie rule, and the NP-hardness theorem. The original's reliability score and probabilistic trust requirement are no longer in the model; learned reliability is future work in `sec_conc.tex`.

### `sec_model.tex`, change 1 of 14

Original line 1 → final line 1.

**Original**

```latex
\section{System Model}
```

**Final**

```latex
\section{System Model and Planning Problem}
```

### `sec_model.tex`, change 2 of 14

Final line 4 added, after original line 3.

**Final**

```latex
The system has three kinds of party: \emph{clients}, which submit tasks and receive results; a single \emph{orchestrator}, which plans and dispatches; and a pool of \emph{agents}, which do the work. This section describes the network, the agents, and the tasks (\S\ref{sec:model:regions}--\S\ref{sec:model:tasks}); how a task is served, and what may go wrong (\S\ref{sec:model:modes}--\S\ref{sec:model:faults}); what a committee costs and how long it takes (\S\ref{sec:model:cost}); and, from these, the planning problem (\S\ref{sec:problem}). Table~\ref{tab:notation} collects the notation.
```

### `sec_model.tex`, change 3 of 14

Original lines 5–15 → final lines 6–70.

**Original**

```latex
\noindent \textbf{Agents.} Let $A = \{a_1, \dots, a_n\}$ be the pool of agents.
%We assume agents are \emph{operationally homogeneous}: no agent is designated in advance as more or less trustworthy than any other, and consequently we do not attach a fault-tolerance class to individual agents.
Each agent $a_i$ is a tuple $a_i = \bigl( \Skill(a_i),\ c_i,\ k_i,\ \Loc(a_i),\ \Capacity(a_i),\ \Rel(a_i) \bigr)$ where
\begin{itemize}[leftmargin=1.2em,itemsep=3pt,topsep=3pt]
  \item \textbf{$\Skill(a_i) \subseteq \Sigma$} where $\Sigma$ is a global skill universe (e.g., \{\textit{nlp}, \textit{image-gen}, \textit{sql}, \textit{code-exec}, \textit{vision}, \dots\}).
  %Skills may optionally carry a \emph{proficiency} $q_i(s) \in [0,1]$ for $s \in \Skill(a_i)$, so partial/graded matching is possible rather than only boolean coverage.
  \item The \emph{compute cost} \textbf{$c_i \in \mathbb{R}_{>0}$}: a fixed price agent $a_i$ charges for performing a unit of computation required by a task.
  \item The \emph{communication cost} \textbf{$k_i \in \mathbb{R}_{\ge 0}$}: a fixed price agent $a_i$ charges for participating in one round of inter-agent communication (e.g., sending or receiving one protocol message) when it is placed in a multi-agent group. This is what makes running a consensus protocol over a group of agents costlier than querying a single agent.
  \item \textbf{$\Loc(a_i)$}: a position in a metric space (an abstract network-distance embedding). Combined with a client's location, this gives a latency function $d(c_j, a_i)$ (round-trip network latency).
  \item \textbf{$\Capacity(a_i)$}: the maximum number of tasks the agent can serve concurrently before queueing delay grows.
  \item \textbf{$\Rel(a_i) \in [0,1]$}: an empirically estimated reliability score, which is the probability that $a_i$ returns a correct, timely response to a task it is skill-qualified for. $\Rel(a_i)$ is an average-case statistical estimate, continually refined from observed outcomes.
```

**Final**

```latex
\begin{table}[t]
\caption{Notation.}
\label{tab:notation}
\small
\begin{tabularx}{\columnwidth}{@{}lX@{}}
\toprule
Symbol & Meaning \\
\midrule
$T$, $A$, $\mathcal{R}$ & tasks of the batch; agents; regions \\
$o$, $c_t$ & the orchestrator; the client of task $t$ \\
$w_{ti}$, $e_{ti}$ & agent $i$'s quoted price and execution time for task $t$ \\
$\mu(a,b)$, $\lat(a,b)$ & price and latency of one message between the regions of parties $a$ and $b$ \\
$B_t$, $R_t$ & budget of $t$; time from the planning time to its deadline \\
$M_t$, $f_t$ & modes allowed for $t$; faults to tolerate \\
$u_i$ & free slots of agent $i$ \\
$n$ & committee size: $1$, $2f{+}1$, or $3f{+}1$ \\
$G$, $L$ & a committee; its leader (in BFT, its primary) \\
$\Hsum(G,P)$, $\Ssum(G)$ & price of one message from $P$ to every other member; of one message per pair \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Locations, regions, and links}
\label{sec:model:regions}

Every party has geographic coordinates. The network is described by a set of \emph{regions} $\mathcal{R}$, each with a center, and a \emph{link table}: for every unordered pair of regions $\{r, r'\}$, including $r = r'$, a message price $\mu(r,r') \in \mathbb{Z}_{>0}$ in credits and a latency $\lat(r,r') \in \mathbb{Z}_{>0}$ in milliseconds. Both tables are symmetric and satisfy the triangle inequality, so a direct link is never dearer or slower than a detour. Each party belongs to the region whose center is nearest, by geodesic distance on the WGS84 ellipsoid~\cite{karney2013algorithms}, with ties going to the smallest region name. For parties $a$ and $b$ we write $\mu(a,b)$ and $\lat(a,b)$ for the entries of their regions.

Location therefore acts only through message prices and link latencies; distance itself carries no cost. Regions are never declared by a party. The centers and the link table are written by an operator or derived from the agents' locations (\S\ref{sec:planning:regions}). Working with regions makes every price and latency an integer lookup. As \S\ref{sec:planning} shows, it also lets the search treat all agents of a region alike.

\subsection{Agents and quotes}

An agent $i$ has a set of skills $\mathcal{S}(i) \subseteq \Sigma$ from a global skill universe; the modes it supports; the kinds of task it can execute and the result formats it can produce; a number $u_i$ of free slots, which bounds the tasks it serves at once; and an availability flag with a heartbeat. For each task $t$, agent $i$ gives a \emph{quote}: an integer price $w_{ti}$ in credits and an execution time $e_{ti}$ in milliseconds, valid until an expiry time.

Quotes can be derived from node profiles. Let task $t$ have a prompt of $p_t$ tokens, and let agent $i$ answer it with $\ell_{ti}$ output tokens, drawn from the agent's distribution for the task's category (math, code, \dots). The response time is the time to the first token, plus a prefill time per prompt token, plus a time per output token, scaled by a lognormal jitter factor with median 1:
\[
d_{ti} = \bigl(\tau^{\mathrm{first}}_i + p_t\,\tau^{\mathrm{pre}}_i + \ell_{ti}\,\tau^{\mathrm{out}}_i\bigr)\, e^{\sigma_i Z},
\]
with $Z$ standard normal. A request costs either the GPU time it occupies or its tokens:
\[
\mathit{price}_{ti} =
\begin{cases}
g_i\,\rho_i\,d_{ti} & \text{billed by GPU time,}\\
p_t\,\rho^{\mathrm{in}}_i + \ell_{ti}\,\rho^{\mathrm{out}}_i & \text{billed by tokens,}
\end{cases}
\]
for $g_i$ GPUs at $\rho_i$ per GPU-hour ($d_{ti}$ in hours), or $\rho^{\mathrm{in}}_i$ and $\rho^{\mathrm{out}}_i$ per prompt and output token. The quote takes the time at a percentile $q$ (the 90th by default) and the mean price, rounded up to whole milliseconds and whole credits, with one credit worth $\beta$ US dollars:
\[
e_{ti} = \bigl\lceil Q_q(d_{ti}) \bigr\rceil, \qquad
w_{ti} = \bigl\lceil \mathbb{E}[\mathit{price}_{ti}] / \beta \bigr\rceil,
\]
where $Q_q$ is the $q$-quantile; both are estimated from 20{,}000 samples. For example, our catalog, built from published figures, gives an 8B model on one H100 $\tau^{\mathrm{first}} = 6.4$\,ms, $\tau^{\mathrm{pre}} = 0.014$\,ms, $\tau^{\mathrm{out}} = 4.58$\,ms, and no jitter ($\sigma = 0$, as for every node in the catalog). Its math answers are exponentially distributed with a mean of 553 tokens, so the 90th percentile is about 1{,}280 tokens. A math request with a 200-token prompt therefore takes $e_{ti} \approx (6.4 + 200 \cdot 0.014 + 1{,}280 \cdot 4.58)\,\mathrm{ms} \approx 5.9$\,s, and its mean time of 2.5\,s at US\$4.29 per GPU-hour costs about US\$0.003. The spread across nodes is wide: the same request takes 118\,s and US\$0.12 on a 70B reasoning model on two H100s, and 6.9\,s and US\$0.0007 through a hosted API.

\subsection{Tasks}
\label{sec:model:tasks}

A task $t$ states its required skills $\mathcal{S}(t)$; the kind of execution and the result format it needs; a budget $B_t$ in credits; a deadline, which leaves $R_t$ milliseconds after the planning time; the modes $M_t \subseteq \{\mdirect, \mcft, \mbft\}$ it allows; the number of faults $f_t$ to tolerate; and the location of its client $c_t$. The orchestrator plans a batch $T$ of tasks at a known planning time. All time checks use that time, never a wall clock.

\subsection{Modes, committees, and leaders}
\label{sec:model:modes}

A task is served in one of three modes:
\begin{itemize}
  \item \mdirect: one agent, allowed only when $f_t = 0$. Its output is the result.
  \item \mcft: a committee of $n = 2f_t + 1$ agents that tolerates $f_t$ crashed members.
  \item \mbft: a committee of $n = 3f_t + 1$ agents that tolerates $f_t$ members behaving arbitrarily.
```

### `sec_model.tex`, change 4 of 14

Final line 72 added, after original line 16.

**Final**

```latex
The allowed modes are the client's authorization. The planner never lowers $f_t$ and never uses a mode the task did not allow. At $f_t = 0$ the three modes remain distinct options with distinct protocols and prices.
```

### `sec_model.tex`, change 5 of 14

Final line 74 added, after original line 17.

**Final**

```latex
Each committee $G$ has a \emph{leader} $L \in G$ (in BFT, the first \emph{primary}). The planner chooses the leader, because the leader determines the cost of the protocol's messages.
```

### `sec_model.tex`, change 6 of 14

Original lines 19–26 → final lines 76–86.

**Original**

```latex
\noindent \textbf{Tasks.} Let $C = \{c_1, \dots, c_k\}$ be clients, each submitting a stream of tasks. A task $t$ is characterized by a tuple
$t = \bigl( \Skill(t),\ \Deadline(t),\ \Budget(t),\allowbreak \TrustReq(t),\ \Loc(c_j) \bigr)$ where
\begin{itemize}[leftmargin=1.2em,itemsep=3pt,topsep=3pt]
  \item \textbf{$\Skill(t) \subseteq \Sigma$}: the skill set required to solve $t$.
  \item \textbf{$\Deadline(t)$}: a hard deadline for performing the task.
  \item \textbf{$\Budget(t)$}: a cost ceiling the client is willing to pay to have $t$ served.
  \item \textbf{$\TrustReq(t)$} $\in \{\text{none}, \text{crash-tolerant}, \text{byz.-tolerant}\}$ and fault threshold $f$: the level of fault tolerance the client requires for $t$.
  \item \textbf{$\Loc(c_j)$}: the submitting client's position.
```

**Final**

```latex
\paragraph{Individual eligibility.} Every member must be able to do the \emph{whole} task alone. An agent $i$ is \emph{eligible} for task $t$ in mode $m$ if it is available, its heartbeat is recent, $\mathcal{S}(t) \subseteq \mathcal{S}(i)$, it supports $m$, the task's kind of execution, and its result format, and its quote is unexpired. Skills are never pooled across a committee, because the protocols compare whole outputs: a member that cannot produce a complete answer cannot be outvoted or ranked meaningfully. We write $\elig_{tm}$ for the eligible agents.

\paragraph{Capacity.} A member holds one of its slots from dispatch until it has stopped working on the task, and this includes a member that only stands by in case it is needed. An agent is never a member of more than $u_i$ committees at once.

\subsection{Fault and trust model}
\label{sec:model:faults}

The orchestrator is trusted. It plans and dispatches, and then takes no further part in agreement: a committee reaches its decision itself and answers the client directly. Members are third parties. The fault model depends on the mode:
\begin{itemize}
  \item In \mcft, up to $f$ members, the leader included, may crash. Members do not lie.
  \item In \mbft, up to $f$ members, the primary included, may deviate arbitrarily from the protocol. They may collude, coordinate outside the network, and read every message sent to them. Signatures cannot be forged and hashes do not collide.
```

### `sec_model.tex`, change 7 of 14

Final line 88 added, after original line 27.

**Final**

```latex
Safety never depends on timing. Progress assumes partial synchrony~\cite{dwork1988consensus}: after some unknown time, messages between correct members arrive within known bounds.
```

### `sec_model.tex`, change 8 of 14

Original line 29 → final line 90.

**Original**

```latex
The $\Deadline(t)$, $\Budget(t)$, and $\TrustReq(t)$ parameters together can be presented as an SLA with multiple possible client-defined options.
```

**Final**

```latex
\paragraph{Agreement is not correctness.} An honest LLM agent can be wrong, and several honest agents can agree on a wrong answer. The protocols of \S\ref{sec:protocols} guarantee that the committee reaches one decision that faulty members cannot subvert, and they bound how far faulty members can move it. They make no claim about the quality of the answer, and neither does the planner.
```

### `sec_model.tex`, change 9 of 14

Original line 31 → final lines 92–93.

**Original**

```latex
We define trust as a property of the task and the client's policy toward the system. A client that trusts the system unconditionally sets $\TrustReq(t) = \text{none}$ and is content with a single agent's response. A client that only wants protection against an agent crashing or omitting a response sets $\TrustReq(t) = \text{crash-tolerant}$. A client that wants the returned answer to be correct even if some assigned agent hallucinates or otherwise returns an arbitrarily wrong answer sets $\TrustReq(t) = \text{byzantine-tolerant}$. Under homogeneity, this requirement determines only how many agents must jointly serve $t$ and which agreement protocol reconciles their outputs.
```

**Final**

```latex
\subsection{Cost and latency estimates}
\label{sec:model:cost}
```

### `sec_model.tex`, change 10 of 14

Original lines 33–35 → final lines 95–104.

**Original**

```latex
\noindent \textbf{Groups.} Given $\TrustReq(t)$ and a client-declared fault threshold $f$ (the number of faulty group members the client wants tolerated), the requirement translates into a required group size $m = |G|$. When $\TrustReq(t) = \text{none}$, a single skill-qualified agent suffices; its response is returned as-is and no agreement protocol runs.
When $\TrustReq(t) = \text{crash-tolerant}$, $2f+1$ skill-qualified agents run a CFT protocol (e.g., Paxos \cite{lamport2001paxos} or Raft~\cite{ongaro2014search}), tolerating up to $f$ members crashing or omitting a response.
Finally, when $\TrustReq(t) = \text{byzantine-tolerant}$, $3f+1$ skill-qualified agents run a BFT protocol (e.g., PBFT~\cite{castro1999practical}) tolerating up to $f$ members behaving arbitrarily, including hallucinating a wrong-but-plausible answer.
```

**Final**

```latex
Before a committee runs, the planner estimates its cost $C$ and its latency $T$, the time until its result reaches the client. Both have four parts: the dispatch, the members' model calls, the protocol's messages, and the reply. Cost adds up every part over all members and messages; latency follows the longest chain, so it takes maxima where cost takes sums. For a committee $G$ of size $n$ with leader $L$, and a member $P \in G$, let
\[
\Hsum(G,P) = \textstyle\sum_{i \in G,\, i \neq P} \mu(P,i), \qquad \Ssum(G) = \textstyle\sum_{\{i,j\} \subseteq G} \mu(i,j)
\]
be the price of one message from $P$ to every other member, and of one message between every pair. A protocol's estimates then take the form
\begin{align*}
C &= K_t + \textstyle\sum_{i \in G}\bigl(c_{ti} + F(i)\bigr) + \alpha\,\Hsum(G,L) + \beta\,\Ssum(G) + C_{\mathrm{reply}},\\
T &= \setup + T_{\mathrm{work}} + h\,\max_{i \neq L}\lat(L,i) + T_{\mathrm{reply}} + \delta.
\end{align*}
In the cost, $K_t = 2\mu(c_t,o)$ prices the task's submission and the notice to its client; $F(i) = 2\mu(o,i)$ the dispatch to member $i$ and its completion notice; $c_{ti}$ member $i$'s model calls (a run, a check, a ranking); $\alpha$ and $\beta$ count the protocol's messages per leader--member link and per pair; and $C_{\mathrm{reply}}$ is $\mu(L,c_t)$ if the leader replies and $\sum_{i}\mu(i,c_t)$ if every member does. In the latency, $\setup$ is the time to plan and dispatch; $T_{\mathrm{work}}$ the time until the model calls the decision waits for are done, the slowest $\lat(o,i) + e_{ti}$ when members work in parallel, with calls made in sequence adding up; $h$ the message hops in sequence; $T_{\mathrm{reply}}$ the reply's latency; and $\delta$ the processing time (signing, verifying, deciding). A direct task is the case $n = 1$: $C = K_t + w_{ta} + F(a) + \mu(a,c_t)$ and $T = \setup + \lat(o,a) + e_{ta} + \lat(a,c_t) + \delta$. Section~\ref{sec:protocols} gives these quantities for our protocols.
```

### `sec_model.tex`, change 11 of 14

Original line 37 → final line 106.

**Original**

```latex
$\TrustReq(t)$ can be presented as $p_{\min}$, a required correctness probability.The worst-case $f$ above is conservative, since it assumes tolerated faults are adversarially placed. Given each candidate agent's empirically estimated $\Rel(a_i)$, the actual probability that a group $G$ returns a correct answer under majority (CFT) or Byzantine-quorum (BFT) voting can be computed by treating per-agent failures as independent Bernoulli events and summing the resulting Poisson-binomial distribution (or bounding it cheaply via a Chernoff-style inequality). This lets $\TrustReq(t)$ be specified directly as a required correctness probability $p_{\min}(t)$ rather than a worst-case $f$, and lets group formation pick the \emph{smallest} $m$ that meets $p_{\min}(t)$ given the reliabilities of currently available agents.
```

**Final**

```latex
Both estimates are conservative. The term $\Ssum(G)$ couples every pair of members, so the planner routes each pair's message through the leader: it prices $\Ssum(G)$ as $(n-1)\Hsum(G,L)$, which by the triangle inequality is never smaller, and counts an all-to-all hop as two hops through the leader. The latency also waits for the slowest member, the right worst case when up to $f$ fast members may crash. The planned cost $\Cplan$ thus never falls below the exact cost $C$; budgets and the objective use $\Cplan$, and a task is charged $C$, so the charge never exceeds the planned cost, nor the planned cost the budget.
```

### `sec_model.tex`, change 12 of 14

Final line 108 added, after original line 38.

**Final**

```latex
With the leader fixed, the planned cost is therefore $K_t$ plus one term per member, which depends only on that member's quote and region and on $L$'s region. The leader adds $c_{tL} + F(L) + \mu(L,c_t)$, and every other member $i$ adds $c_{ti} + F(i) + (\alpha + (n-1)\beta)\,\mu(L,i)$, plus $\mu(i,c_t)$ if every member replies. The search of \S\ref{sec:planning} rests on this separability.
```

### `sec_model.tex`, change 13 of 14

Original lines 40–46 → final line 110.

**Original**

```latex
We define a \textbf{group} $G \subseteq A$ as any candidate subset of agents proposed to jointly service one task, of size $m$. A group has \emph{derived} attributes computed from its members plus the protocol used to reconcile their outputs:
\begin{itemize}[leftmargin=1.2em,itemsep=3pt,topsep=3pt]
  \item \textbf{Group skill coverage}: $\Skill(G) = \bigcap_{a_i \in G} \Skill(a_i)$; every member must be independently able to solve the whole task.
  \item \textbf{Group cost}: $\Cost(G,t) = \sum_{a_i \in G} c_i + \mu_i(G) \cdot k_i$, i.e., the sum of each member's fixed compute cost plus the communication protocol cost where $\mu_i(G)$ is the number of protocol messages $a_i$ sends/receives under $G$'s consensus protocol (e.g., zero for a trusted single agent; 2 for Paxos, 3 for PBFT).
  \item \textbf{Group latency}: $L(c_j,G,t) = L_{Dispatch}(c_j,G) + L_{Compute}(G,t) + L_{Consensus}(G)$, decomposed into: time to get the request from client to all group members, time for the needed member(s) to compute, and consensus latency.
  \item \textbf{Group reliability}: computed via the Poisson-binomial / Chernoff approach given each member's $\Rel(a_i)$ and the group's required threshold $f$ (or $p_{\min}$).
\end{itemize}
```

**Final**

```latex
\paragraph{Worst case.} The work a protocol does can depend on the run: an extra round when members disagree, or a change of leader after a crash. The framework's rule is that every estimate the planner uses (cost, time, slots held) is the worst case the fault model allows, including up to $f$ changes of leader, until profiling shows how often the worst case occurs. Whatever faulty members then do within the fault model, a task stays within its budget. The planner evaluated in \S\ref{sec:eval} still prices only the normal case with a correct leader; \S\ref{sec:protocols} gives the worst-case prices of our protocols.
```

### `sec_model.tex`, change 14 of 14

Original lines 48–51 → final lines 112–132.

**Original**

```latex
When the group size is $m=1$, no coordination is needed; hence the cost $\Cost(G,t)$ is equal to the computation cost $c_i$ of the agent, and latency is equal to the client-agent RTT plus its compute time.
With $m = 2f+1$ (crash fault-tolerant protocols like Paxos), the cost $\Cost(G,t)$ is the sum of the computation cost $c_i$ of the agents within the group plus the cost of two communication rounds between agents. The consensus latency $L_{Consensus}(G)$ would be approximately $2 \cdot \mathrm{RTT}_{\text{intra-group}}$, where $\mathrm{RTT}_{\text{intra-group}}$ is the max pairwise latency among group members.
Similarly, with $m = 3f+1$ (Byzantine fault-tolerant protocols like PBFT), the protocol requires three phases of communication (pre-prepare, prepare, commit), and the consensus latency $L_{Consensus}(G)$ would be approximately $3 \cdot \mathrm{RTT}_{\text{intra-group}}$.
It should be noted that in Paxos, what matters is the latency of the client to the leader and the leader to other replicas (ideally, the $f+1$ fast ones) while in PBFT, the placement of all members relative to each other is important, as the protocol follows two all-to-all communication phases.
```

**Final**

```latex
\subsection{The planning problem}
\label{sec:problem}
\label{sec:problem:statement}

A \emph{candidate} $h = (t, G, m, L)$ is a task $t$, a mode $m \in M_t$, a committee $G \subseteq \elig_{tm}$ with $|G| = n(m, f_t)$, and a leader $L \in G$, such that the planned cost satisfies $\Cplan_h \le B_t$ and the estimated latency $T_h \le R_t$ (\S\ref{sec:model:cost}). The leader is the member with the smallest planned cost among those that satisfy both, with ties going to the smallest agent identifier, so a candidate is identified by $(t, G, m)$. With one binary variable $x_h$ per candidate, and $\mathcal{H}_t$ the candidates of task $t$, the batch plan solves
\begin{align}
\min\ & \textstyle\sum_h \Cplan_h\, x_h \label{eq:ilp}\\
\text{s.t.}\ & \textstyle\sum_{h \in \mathcal{H}_t} x_h = 1 && \forall t \in T \quad \text{(one committee per task)} \notag\\
& \textstyle\sum_{h \ni i} x_h \le u_i && \forall i \in A \quad \text{(capacity)} \notag\\
& x_h \in \{0,1\}. \notag
\end{align}
Membership, the leader, and the maxima of the latency estimate are settled when candidates are built, so the solver sees a set-partitioning problem with packing rows and integer coefficients. Equal-cost plans are common, because two agents in one region with the same quote are interchangeable. The planner returns the \emph{lexicographically first} optimal plan: tasks are taken in identifier order, and each keeps the earliest candidate, by mode and then member identifiers, that an optimal plan can still use (\S\ref{sec:planning:ties}).

\paragraph{Complexity.} Solving the batch exactly is hard in general:

\begin{theorem}
\label{thm:hard}
Deciding whether a batch has a feasible plan is strongly NP-complete. This holds even with one region, CFT committees of three members, loose deadlines, and one slot per agent. Minimizing~\eqref{eq:ilp} is therefore strongly NP-hard.
\end{theorem}

The reduction is from \textsc{3-Partition}~\cite{garey1979computers}: one region, an agent with one slot for each of the $3m$ numbers, quoting that number for every task, and $m$ tasks that allow only three-member \mcft\ committees, each with budget $B$ plus the fixed message cost of such a committee. A feasible plan then uses every agent once and splits the numbers into triples that each sum to $B$. The budgets are essential: with one region, one mode per task, and no binding budget or deadline, the batch problem is a minimum-cost flow. One task's cheapest committee, by contrast, takes polynomial time even under a binding deadline (\S\ref{sec:planning:single}). Whether the problem stays hard without budgets, with several regions and a leader to choose, is open.
```

### Final state of `sec_model.tex`

```latex
\section{System Model and Planning Problem}
\label{sec:model}

The system has three kinds of party: \emph{clients}, which submit tasks and receive results; a single \emph{orchestrator}, which plans and dispatches; and a pool of \emph{agents}, which do the work. This section describes the network, the agents, and the tasks (\S\ref{sec:model:regions}--\S\ref{sec:model:tasks}); how a task is served, and what may go wrong (\S\ref{sec:model:modes}--\S\ref{sec:model:faults}); what a committee costs and how long it takes (\S\ref{sec:model:cost}); and, from these, the planning problem (\S\ref{sec:problem}). Table~\ref{tab:notation} collects the notation.

\begin{table}[t]
\caption{Notation.}
\label{tab:notation}
\small
\begin{tabularx}{\columnwidth}{@{}lX@{}}
\toprule
Symbol & Meaning \\
\midrule
$T$, $A$, $\mathcal{R}$ & tasks of the batch; agents; regions \\
$o$, $c_t$ & the orchestrator; the client of task $t$ \\
$w_{ti}$, $e_{ti}$ & agent $i$'s quoted price and execution time for task $t$ \\
$\mu(a,b)$, $\lat(a,b)$ & price and latency of one message between the regions of parties $a$ and $b$ \\
$B_t$, $R_t$ & budget of $t$; time from the planning time to its deadline \\
$M_t$, $f_t$ & modes allowed for $t$; faults to tolerate \\
$u_i$ & free slots of agent $i$ \\
$n$ & committee size: $1$, $2f{+}1$, or $3f{+}1$ \\
$G$, $L$ & a committee; its leader (in BFT, its primary) \\
$\Hsum(G,P)$, $\Ssum(G)$ & price of one message from $P$ to every other member; of one message per pair \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Locations, regions, and links}
\label{sec:model:regions}

Every party has geographic coordinates. The network is described by a set of \emph{regions} $\mathcal{R}$, each with a center, and a \emph{link table}: for every unordered pair of regions $\{r, r'\}$, including $r = r'$, a message price $\mu(r,r') \in \mathbb{Z}_{>0}$ in credits and a latency $\lat(r,r') \in \mathbb{Z}_{>0}$ in milliseconds. Both tables are symmetric and satisfy the triangle inequality, so a direct link is never dearer or slower than a detour. Each party belongs to the region whose center is nearest, by geodesic distance on the WGS84 ellipsoid~\cite{karney2013algorithms}, with ties going to the smallest region name. For parties $a$ and $b$ we write $\mu(a,b)$ and $\lat(a,b)$ for the entries of their regions.

Location therefore acts only through message prices and link latencies; distance itself carries no cost. Regions are never declared by a party. The centers and the link table are written by an operator or derived from the agents' locations (\S\ref{sec:planning:regions}). Working with regions makes every price and latency an integer lookup. As \S\ref{sec:planning} shows, it also lets the search treat all agents of a region alike.

\subsection{Agents and quotes}

An agent $i$ has a set of skills $\mathcal{S}(i) \subseteq \Sigma$ from a global skill universe; the modes it supports; the kinds of task it can execute and the result formats it can produce; a number $u_i$ of free slots, which bounds the tasks it serves at once; and an availability flag with a heartbeat. For each task $t$, agent $i$ gives a \emph{quote}: an integer price $w_{ti}$ in credits and an execution time $e_{ti}$ in milliseconds, valid until an expiry time.

Quotes can be derived from node profiles. Let task $t$ have a prompt of $p_t$ tokens, and let agent $i$ answer it with $\ell_{ti}$ output tokens, drawn from the agent's distribution for the task's category (math, code, \dots). The response time is the time to the first token, plus a prefill time per prompt token, plus a time per output token, scaled by a lognormal jitter factor with median 1:
\[
d_{ti} = \bigl(\tau^{\mathrm{first}}_i + p_t\,\tau^{\mathrm{pre}}_i + \ell_{ti}\,\tau^{\mathrm{out}}_i\bigr)\, e^{\sigma_i Z},
\]
with $Z$ standard normal. A request costs either the GPU time it occupies or its tokens:
\[
\mathit{price}_{ti} =
\begin{cases}
g_i\,\rho_i\,d_{ti} & \text{billed by GPU time,}\\
p_t\,\rho^{\mathrm{in}}_i + \ell_{ti}\,\rho^{\mathrm{out}}_i & \text{billed by tokens,}
\end{cases}
\]
for $g_i$ GPUs at $\rho_i$ per GPU-hour ($d_{ti}$ in hours), or $\rho^{\mathrm{in}}_i$ and $\rho^{\mathrm{out}}_i$ per prompt and output token. The quote takes the time at a percentile $q$ (the 90th by default) and the mean price, rounded up to whole milliseconds and whole credits, with one credit worth $\beta$ US dollars:
\[
e_{ti} = \bigl\lceil Q_q(d_{ti}) \bigr\rceil, \qquad
w_{ti} = \bigl\lceil \mathbb{E}[\mathit{price}_{ti}] / \beta \bigr\rceil,
\]
where $Q_q$ is the $q$-quantile; both are estimated from 20{,}000 samples. For example, our catalog, built from published figures, gives an 8B model on one H100 $\tau^{\mathrm{first}} = 6.4$\,ms, $\tau^{\mathrm{pre}} = 0.014$\,ms, $\tau^{\mathrm{out}} = 4.58$\,ms, and no jitter ($\sigma = 0$, as for every node in the catalog). Its math answers are exponentially distributed with a mean of 553 tokens, so the 90th percentile is about 1{,}280 tokens. A math request with a 200-token prompt therefore takes $e_{ti} \approx (6.4 + 200 \cdot 0.014 + 1{,}280 \cdot 4.58)\,\mathrm{ms} \approx 5.9$\,s, and its mean time of 2.5\,s at US\$4.29 per GPU-hour costs about US\$0.003. The spread across nodes is wide: the same request takes 118\,s and US\$0.12 on a 70B reasoning model on two H100s, and 6.9\,s and US\$0.0007 through a hosted API.

\subsection{Tasks}
\label{sec:model:tasks}

A task $t$ states its required skills $\mathcal{S}(t)$; the kind of execution and the result format it needs; a budget $B_t$ in credits; a deadline, which leaves $R_t$ milliseconds after the planning time; the modes $M_t \subseteq \{\mdirect, \mcft, \mbft\}$ it allows; the number of faults $f_t$ to tolerate; and the location of its client $c_t$. The orchestrator plans a batch $T$ of tasks at a known planning time. All time checks use that time, never a wall clock.

\subsection{Modes, committees, and leaders}
\label{sec:model:modes}

A task is served in one of three modes:
\begin{itemize}
  \item \mdirect: one agent, allowed only when $f_t = 0$. Its output is the result.
  \item \mcft: a committee of $n = 2f_t + 1$ agents that tolerates $f_t$ crashed members.
  \item \mbft: a committee of $n = 3f_t + 1$ agents that tolerates $f_t$ members behaving arbitrarily.
\end{itemize}
The allowed modes are the client's authorization. The planner never lowers $f_t$ and never uses a mode the task did not allow. At $f_t = 0$ the three modes remain distinct options with distinct protocols and prices.

Each committee $G$ has a \emph{leader} $L \in G$ (in BFT, the first \emph{primary}). The planner chooses the leader, because the leader determines the cost of the protocol's messages.

\paragraph{Individual eligibility.} Every member must be able to do the \emph{whole} task alone. An agent $i$ is \emph{eligible} for task $t$ in mode $m$ if it is available, its heartbeat is recent, $\mathcal{S}(t) \subseteq \mathcal{S}(i)$, it supports $m$, the task's kind of execution, and its result format, and its quote is unexpired. Skills are never pooled across a committee, because the protocols compare whole outputs: a member that cannot produce a complete answer cannot be outvoted or ranked meaningfully. We write $\elig_{tm}$ for the eligible agents.

\paragraph{Capacity.} A member holds one of its slots from dispatch until it has stopped working on the task, and this includes a member that only stands by in case it is needed. An agent is never a member of more than $u_i$ committees at once.

\subsection{Fault and trust model}
\label{sec:model:faults}

The orchestrator is trusted. It plans and dispatches, and then takes no further part in agreement: a committee reaches its decision itself and answers the client directly. Members are third parties. The fault model depends on the mode:
\begin{itemize}
  \item In \mcft, up to $f$ members, the leader included, may crash. Members do not lie.
  \item In \mbft, up to $f$ members, the primary included, may deviate arbitrarily from the protocol. They may collude, coordinate outside the network, and read every message sent to them. Signatures cannot be forged and hashes do not collide.
\end{itemize}
Safety never depends on timing. Progress assumes partial synchrony~\cite{dwork1988consensus}: after some unknown time, messages between correct members arrive within known bounds.

\paragraph{Agreement is not correctness.} An honest LLM agent can be wrong, and several honest agents can agree on a wrong answer. The protocols of \S\ref{sec:protocols} guarantee that the committee reaches one decision that faulty members cannot subvert, and they bound how far faulty members can move it. They make no claim about the quality of the answer, and neither does the planner.

\subsection{Cost and latency estimates}
\label{sec:model:cost}

Before a committee runs, the planner estimates its cost $C$ and its latency $T$, the time until its result reaches the client. Both have four parts: the dispatch, the members' model calls, the protocol's messages, and the reply. Cost adds up every part over all members and messages; latency follows the longest chain, so it takes maxima where cost takes sums. For a committee $G$ of size $n$ with leader $L$, and a member $P \in G$, let
\[
\Hsum(G,P) = \textstyle\sum_{i \in G,\, i \neq P} \mu(P,i), \qquad \Ssum(G) = \textstyle\sum_{\{i,j\} \subseteq G} \mu(i,j)
\]
be the price of one message from $P$ to every other member, and of one message between every pair. A protocol's estimates then take the form
\begin{align*}
C &= K_t + \textstyle\sum_{i \in G}\bigl(c_{ti} + F(i)\bigr) + \alpha\,\Hsum(G,L) + \beta\,\Ssum(G) + C_{\mathrm{reply}},\\
T &= \setup + T_{\mathrm{work}} + h\,\max_{i \neq L}\lat(L,i) + T_{\mathrm{reply}} + \delta.
\end{align*}
In the cost, $K_t = 2\mu(c_t,o)$ prices the task's submission and the notice to its client; $F(i) = 2\mu(o,i)$ the dispatch to member $i$ and its completion notice; $c_{ti}$ member $i$'s model calls (a run, a check, a ranking); $\alpha$ and $\beta$ count the protocol's messages per leader--member link and per pair; and $C_{\mathrm{reply}}$ is $\mu(L,c_t)$ if the leader replies and $\sum_{i}\mu(i,c_t)$ if every member does. In the latency, $\setup$ is the time to plan and dispatch; $T_{\mathrm{work}}$ the time until the model calls the decision waits for are done, the slowest $\lat(o,i) + e_{ti}$ when members work in parallel, with calls made in sequence adding up; $h$ the message hops in sequence; $T_{\mathrm{reply}}$ the reply's latency; and $\delta$ the processing time (signing, verifying, deciding). A direct task is the case $n = 1$: $C = K_t + w_{ta} + F(a) + \mu(a,c_t)$ and $T = \setup + \lat(o,a) + e_{ta} + \lat(a,c_t) + \delta$. Section~\ref{sec:protocols} gives these quantities for our protocols.

Both estimates are conservative. The term $\Ssum(G)$ couples every pair of members, so the planner routes each pair's message through the leader: it prices $\Ssum(G)$ as $(n-1)\Hsum(G,L)$, which by the triangle inequality is never smaller, and counts an all-to-all hop as two hops through the leader. The latency also waits for the slowest member, the right worst case when up to $f$ fast members may crash. The planned cost $\Cplan$ thus never falls below the exact cost $C$; budgets and the objective use $\Cplan$, and a task is charged $C$, so the charge never exceeds the planned cost, nor the planned cost the budget.

With the leader fixed, the planned cost is therefore $K_t$ plus one term per member, which depends only on that member's quote and region and on $L$'s region. The leader adds $c_{tL} + F(L) + \mu(L,c_t)$, and every other member $i$ adds $c_{ti} + F(i) + (\alpha + (n-1)\beta)\,\mu(L,i)$, plus $\mu(i,c_t)$ if every member replies. The search of \S\ref{sec:planning} rests on this separability.

\paragraph{Worst case.} The work a protocol does can depend on the run: an extra round when members disagree, or a change of leader after a crash. The framework's rule is that every estimate the planner uses (cost, time, slots held) is the worst case the fault model allows, including up to $f$ changes of leader, until profiling shows how often the worst case occurs. Whatever faulty members then do within the fault model, a task stays within its budget. The planner evaluated in \S\ref{sec:eval} still prices only the normal case with a correct leader; \S\ref{sec:protocols} gives the worst-case prices of our protocols.

\subsection{The planning problem}
\label{sec:problem}
\label{sec:problem:statement}

A \emph{candidate} $h = (t, G, m, L)$ is a task $t$, a mode $m \in M_t$, a committee $G \subseteq \elig_{tm}$ with $|G| = n(m, f_t)$, and a leader $L \in G$, such that the planned cost satisfies $\Cplan_h \le B_t$ and the estimated latency $T_h \le R_t$ (\S\ref{sec:model:cost}). The leader is the member with the smallest planned cost among those that satisfy both, with ties going to the smallest agent identifier, so a candidate is identified by $(t, G, m)$. With one binary variable $x_h$ per candidate, and $\mathcal{H}_t$ the candidates of task $t$, the batch plan solves
\begin{align}
\min\ & \textstyle\sum_h \Cplan_h\, x_h \label{eq:ilp}\\
\text{s.t.}\ & \textstyle\sum_{h \in \mathcal{H}_t} x_h = 1 && \forall t \in T \quad \text{(one committee per task)} \notag\\
& \textstyle\sum_{h \ni i} x_h \le u_i && \forall i \in A \quad \text{(capacity)} \notag\\
& x_h \in \{0,1\}. \notag
\end{align}
Membership, the leader, and the maxima of the latency estimate are settled when candidates are built, so the solver sees a set-partitioning problem with packing rows and integer coefficients. Equal-cost plans are common, because two agents in one region with the same quote are interchangeable. The planner returns the \emph{lexicographically first} optimal plan: tasks are taken in identifier order, and each keeps the earliest candidate, by mode and then member identifiers, that an optimal plan can still use (\S\ref{sec:planning:ties}).

\paragraph{Complexity.} Solving the batch exactly is hard in general:

\begin{theorem}
\label{thm:hard}
Deciding whether a batch has a feasible plan is strongly NP-complete. This holds even with one region, CFT committees of three members, loose deadlines, and one slot per agent. Minimizing~\eqref{eq:ilp} is therefore strongly NP-hard.
\end{theorem}

The reduction is from \textsc{3-Partition}~\cite{garey1979computers}: one region, an agent with one slot for each of the $3m$ numbers, quoting that number for every task, and $m$ tasks that allow only three-member \mcft\ committees, each with budget $B$ plus the fixed message cost of such a committee. A feasible plan then uses every agent once and splits the numbers into triples that each sum to $B$. The budgets are essential: with one region, one mode per task, and no binding budget or deadline, the batch problem is a minimum-cost flow. One task's cheapest committee, by contrast, takes polynomial time even under a binding deadline (\S\ref{sec:planning:single}). Whether the problem stays hard without budgets, with several regions and a leader to choose, is open.
```

---

## `sec_planning.tex` (new)

New. The planning algorithms: exact enumeration; one task's cheapest committee (Algorithm 1 and a proposition); the bounded batch search (Algorithm 2); one plan among equal optima; regions from agent locations. Replaces the three-layer hybrid of `sec-hybrid-framework.tex` and the algorithms of `sec-algorithm-sketch.tex`.

### `sec_planning.tex`, change 1 of 1

The whole file is new (lines 1–92). Its text is the final state below.

### Final state of `sec_planning.tex`

```latex
\section{Planning Algorithms}
\label{sec:planning}

The planner first counts the committees the batch could form, $\sum_{t}\sum_{m \in M_t}\binom{|\elig_{tm}|}{n(m,f_t)}$. Up to a generation limit ($10^5$ by default) it enumerates them (\S\ref{sec:planning:exact}); beyond it, it uses a bounded search (\S\ref{sec:planning:bounded}) built on an exact search for one task's cheapest committee (\S\ref{sec:planning:single}). Both end with the integer program~\eqref{eq:ilp}, the choice among equal optima (\S\ref{sec:planning:ties}), and a validator. Independent of candidate generation, the validator rebuilds every chosen candidate from the inputs with explicit message lists, repeats the eligibility checks and the leader choice, and checks coverage, capacity, and the objective; no plan is accepted without it.

\subsection{Exact enumeration}
\label{sec:planning:exact}

The planner builds every committee, chooses its leader, keeps the candidates within budget and deadline, and solves~\eqref{eq:ilp} with SCIP~\cite{achterberg2009scip}, which returns a proven optimum or proves infeasibility. Enumeration grows as $\binom{|\elig_{tm}|}{n}$: with 30 eligible agents and $f = 2$, a single task already has $142{,}506$ CFT and $2{,}035{,}800$ BFT committees.

\subsection{One task's cheapest committee}
\label{sec:planning:single}

By the separability of \S\ref{sec:model:cost}, once the leader's region $\rho$ is fixed, each agent has a price tag $\tau_\rho(i)$: its quote plus an offset set by its region. Without a binding deadline, the cheapest committee led from $\rho$ is the $n$ agents with the smallest tags, at least one of them in $\rho$ to lead.

A deadline couples the members through the maximum terms of the latency estimate (\S\ref{sec:model:cost}). The search therefore fixes \emph{caps} on them: $\lambda$ on the latency from the leader to its farthest follower and, when every member replies, $\gamma$ on the latency from the farthest member to the client. With the caps fixed, the deadline is a test on each agent alone,
\[
\lat(o,i) + e_{ti} \le R_t - \setup - \delta - h\lambda - \gamma',
\]
where $h$ is the protocol's number of hops in sequence (\S\ref{sec:model:cost}) and $\gamma'$ is $\lat(\rho, c_t)$ if the leader replies or $\gamma$ if every member does, and the cheapest $n$ agents that pass are optimal for those caps. Only latencies that occur are useful caps: at most $|\mathcal{R}|$, or $|\mathcal{R}|^2$ when every member replies. They are tried in order of a lower bound, until the bound cannot beat the best committee found. Two prunings keep this fast: per region, only agents with fewer than $n$ cheaper agents that are at least as fast are considered; and when only a task's overall cheapest committee is needed, leader regions are tried in order of their unconstrained optimum, stopping when it cannot win. Every leader region must be tried, because compute prices differ between regions and the cheapest committee need not be led from near the client.

\begin{algorithm}[t]
\caption{\textsc{CheapestCommittee}$(t, m)$: one task's cheapest committee per leader region.}
\label{alg:single}
\footnotesize
\begin{algorithmic}[1]
\State $n \gets n(m, f_t)$; $\mathit{tops}[r] \gets$ the $n$ cheapest agents of $\elig_{tm}$ in region $r$ with a free slot
\ForAll{regions $\rho$ with an eligible agent}
  \State $G \gets$ leader in $\rho$ plus the cheapest tags $\tau_\rho$ in $\mathit{tops}$ \Comment{no deadline}
  \If{$T(G) \le R_t$} $\mathit{best}[\rho] \gets G$; \textbf{continue} \EndIf
  \State $\mathit{caps} \gets$ the distinct follower radii $\lambda$ (and, for BFT, client radii $\gamma$) that leave time $\ge 0$
  \ForAll{caps in increasing order of their lower bound}
    \If{lower bound $\ge \Cplan(\mathit{best}[\rho])$} \textbf{break} \EndIf
    \State $\mathit{allowed} \gets$ agents of regions within the caps whose $\lat(o,i) + e_{ti}$ fits the time left
    \State $G' \gets$ leader in $\rho$ plus the cheapest tags in $\mathit{allowed}$
    \State $\mathit{best}[\rho] \gets$ the cheaper of $\mathit{best}[\rho]$ and $G'$
  \EndFor
\EndFor
\State \Return $\{\mathit{best}[\rho] : \Cplan(\mathit{best}[\rho]) \le B_t\}$
\end{algorithmic}
\end{algorithm}

For each leader region $\rho$, Algorithm~\ref{alg:single} returns a committee of least planned cost among those led from $\rho$ that meet the deadline and the budget, or none if there is none, in time polynomial in $|A|$ and $|\mathcal{R}|$.

\subsection{Bounded batch search}
\label{sec:planning:bounded}

For batches too large to enumerate, the integer program gets a short list of candidates per task (Algorithm~\ref{alg:bounded}). The committees of step 1 are each cheapest for their own task, so they may compete for the same agents; the greedy committees of step 2 fit together, so the pool contains a complete plan; the solver combines both. Each part alone performs worse (\S\ref{sec:eval:quality}).

\begin{algorithm}[t]
\caption{\textsc{BoundedPlan}$(T)$: candidate pool and batch plan.}
\label{alg:bounded}
\footnotesize
\begin{algorithmic}[1]
\ForAll{$t \in T$, $m \in M_t$} \Comment{step 1: exact per task}
  \State $\mathit{pool}[t] \mathrel{+}= \textsc{CheapestCommittee}(t, m)$
  \If{$\mathit{pool}[t] = \emptyset$ after all modes} \Return \textsc{Infeasible}$(t)$ \EndIf
\EndFor
\State $\mathit{order} \gets T$ by increasing slack (eligible agents minus committee size) \Comment{step 2: greedy}
\Repeat
  \State $\mathit{slots} \gets u$; $\mathit{stuck} \gets \bot$
  \ForAll{$t \in \mathit{order}$}
    \State $G \gets$ cheapest committee of $t$ over $M_t$ among agents with $\mathit{slots} > 0$
    \If{none} $\mathit{stuck} \gets t$; \textbf{break} \EndIf
    \State $\mathit{greedy}[t] \gets G$; decrement $\mathit{slots}$ of $G$'s members
  \EndFor
  \If{$\mathit{stuck} \ne \bot$} move $\mathit{stuck}$ to the front of $\mathit{order}$ \EndIf
\Until{$\mathit{stuck} = \bot$, or $\mathit{stuck}$ was already first}
\If{$\mathit{stuck} = \bot$} $\mathit{pool}[t] \mathrel{+}= \mathit{greedy}[t]$ for every $t \in T$ \EndIf \Comment{only a complete plan}
\State rebuild every pooled committee as a candidate \Comment{step 3: exact choice}
\State \Return the solution of~\eqref{eq:ilp} over the pool, or \textsc{Unresolved}
\end{algorithmic}
\end{algorithm}

Pooled committees are rebuilt by the same candidate builder as in enumeration, and the validator checks the plan, so a defect in the search can cost optimality but cannot produce an invalid plan. A bounded plan is the best over its pool, not a proven optimum. A pool without a plan yields \textsc{Unresolved}, never \textsc{Infeasible}; only a task with no committee in step 1, which is exact, proves infeasibility.

\subsection{One plan among equal optima}
\label{sec:planning:ties}

The planner returns the lexicographically first optimal plan (\S\ref{sec:problem:statement}). Once the optimum $z^\ast$ is proven, candidates whose reduced cost exceeds $z^\ast - z_{\mathrm{LP}}$, the gap to the linear relaxation, are discarded. Tasks are then taken in identifier order, and each keeps its earliest candidate that an optimal plan can still use, as decided by further solves restricted to optimal plans, several tasks per solve. When this finishes within the time limit, the plan depends only on the instance, not on the solver's seed or version; otherwise it is still optimal but marked as not tie-broken.

\subsection{Regions from agent locations}
\label{sec:planning:regions}

Region tables can be written by an operator or derived from the agents' locations:
\begin{enumerate}
  \item \textbf{Cluster} the distinct agent locations by complete linkage over great-circle distances: merge the two clusters whose farthest-apart members are closest, until a merge would exceed a width limit $W$~\cite{murtagh1983survey,mullner2011modern}.
  \item \textbf{Centers.} In each cluster, the location whose farthest cluster-mate is nearest becomes the center.
  \item \textbf{Assign} every party by the nearest-center rule of \S\ref{sec:model:regions}. Only agents are clustered; clients and the orchestrator never shape a region.
  \item \textbf{Links.} Each link is priced from the two farthest-apart agents it serves: latency is a base plus a rate per distance, rounded up, and the price is a base of at least one credit plus one step per full distance unit.
\end{enumerate}
Both tables satisfy the triangle inequality, no link latency is below the distance-based latency of two agents it serves, and the result does not depend on the order of the input. We chose complete linkage over density-based clustering~\cite{ester1996density}, which chains neighbors: seven cities from Washington to Boston became one 634\,km cluster, against four of at most 113\,km. Derived links overstate latency by roughly the regions' width, and each isolated agent forms its own region, which raises planning time (\S\ref{sec:eval:time}).
```

---

## `sec_protocols.tex` (new)

New. The agreement protocols: why LLM committees need their own; propose, amend, rate (crash-tolerant; change of leader, the one-answer theorem, cost table); rank, then agree (Byzantine-tolerant; the median rule, proofs against a primary that equivocates, change of primary, cost); how the planner prices them. It inputs the two flow-chart figures.

### `sec_protocols.tex`, change 1 of 1

The whole file is new (lines 1–153). Its text is the final state below.

### Final state of `sec_protocols.tex`

```latex
\section{Agreement Protocols for LLM Committees}
\label{sec:protocols}

\subsection{Why LLM committees need their own protocols}
\label{sec:protocols:why}

State machine replication assumes deterministic replicas: given the same input, correct replicas produce the same output, so a quorum of identical outputs decides~\cite{schneider1990implementing,castro1999practical}. LLM agents break this assumption. Correct members word the same result differently: \texttt{1/4}, \texttt{0.25}, and \texttt{2/8} are all correct, correct programs rarely match character for character, and free text never does. Normalizing outputs into comparable keys works only for tasks with one canonical answer, so we compare outputs as written, and a quorum of identical outputs often never forms. Byzantine members make this worse: if the $f$ faulty members of a $3f{+}1$ committee stay silent, all $2f{+}1$ honest members must match. Even if each is right with probability $0.9$, independently, and right answers are written identically, a four-member committee then decides correctly in only $72.9\%$ of tasks (\S\ref{sec:eval:protocols}). Mixing models may make errors less correlated, but common-mode failures remain~\cite{knight1986experimental,ron2026nversion,he2026honest}.

The protocols below therefore agree on \emph{one of several different outputs}. They keep the classical guarantees and make no claim about correctness (\S\ref{sec:model:faults}):
\begin{itemize}
  \item For \mcft: every answer that reaches the client is the same answer, and an answer always comes while at most $f$ members, the leader included, crash.
  \item For \mbft: correct members never decide differently, a decision comes once the network is timely, the members that lie can move the result only within bounds set by the honest members, and a primary that equivocates leaves signed proof.
\end{itemize}
Neither protocol uses rounds of debate. More discussion rounds have been observed to lower accuracy, while more agents raised it~\cite{kaesberg2025voting}, and debate's gains depend strongly on its configuration~\cite{smit2024should}. A member's judgment of outputs, whether a check or a ranking, is one more model call, with a price and a time of its own. The protocol logic itself (counting, waiting, signing, and changing leaders) runs as ordinary code and is never delegated to a model, because LLM agents prompted to run a consensus protocol often fail to agree~\cite{berdoz2026can,anand2026resilient}.

\subsection{Crash tolerance: propose, amend, rate}
\label{sec:protocols:cft}

One member, the leader, runs the task, and the others check its output instead of running the task themselves. If more than $f$ members approve, the leader's own vote included, the output is the answer. Otherwise each member that disagreed writes its own version, and the committee ranks the versions. An answer reaches the client only once a majority of the committee holds it, so the next member in a fixed order can take over from a crashed leader without the client ever receiving two different answers.

\input{fig_cft_flow}

\paragraph{Steps.} Figure~\ref{fig:cftflow} shows the message flow. The committee has $n = 2f + 1$ members. The order of leaders is the planner's leader $L$, then the other members by identifier, and view $v$ is led by the $(v{+}1)$-th member of the order.
\begin{enumerate}
  \item \emph{Dispatch} ($n$ messages). The orchestrator sends every member the task, the committee, $f$, the order of leaders, and the time limits.
  \item \emph{Proposal.} The leader runs the task.
  \item \emph{Ballot} ($n-1$). The leader sends the view, the task, and its output to each follower.
  \item \emph{Check.} Each follower checks the output in one model call. It approves, or it rejects with a justification and, in the same call, writes its own complete version.
  \item \emph{Reply} ($\le n-1$). Each follower sends approve or reject to the leader. A follower that rejected also sends its version to every other member ($\le (n-1)^2$).
  \item \emph{Vote.} With $f$ approvals, $f + 1 > f$ counting the leader's own, the leader's output is the answer. The leader moves on as soon as $f$ followers approve, without waiting for the rest. It goes to the amendment round as soon as more than $f$ followers have rejected. At the ballot's time limit it takes its own output if no follower rejected, and otherwise goes to the amendment round.
  \item \emph{Amendment round} ($\le 2(n-1)$). The leader sends a ranking request, listing its output and the version of each member that rejected in time, to the members that replied in time. Each of them ranks every listed version, its own included, and returns the ranking. The leader ranks too. A version's score is the weighted sum of its places (1 is best), and the lowest score wins. Weights are equal until members' proficiency is measured. Ties go to the version that more members wrote, then to the smallest digest. The leader decides with the rankings it holds when all have arrived or at the ranking time limit. Its own ranking is always among them, so a live leader always reaches an answer.
  \item \emph{Store} ($2(n-1)$). The leader sends the view and the answer to every follower, and each follower stores it and acknowledges.
  \item \emph{Release} ($1 + (n-1)$). With $f$ acknowledgements, so that $f+1$ members hold the answer, the leader sends it to the client and a decided notice to the followers.
\end{enumerate}
Identical versions, with the same canonical digest, are one candidate. The result reports how it was reached, by vote or by ranking, with its approvals and the members that stayed silent. An answer taken at the ballot's time limit without a rejection may have been checked by fewer than $f$ followers.

\paragraph{Change of leader.} A follower expects, from the leader of its view: the ballot within a time limit of entering the view, which covers one run and two hops; after its reply, a ranking request or a store within the ballot time limit plus one hop; after its ranking, a store within the ranking time limit plus one hop; after its acknowledgement, the decided notice. When a limit ends, the follower sends the next leader in the order a \emph{takeover request}. The request carries the answer the follower has stored and its view, the output of the latest ballot it received, and its reply to that ballot. From then on the follower stores nothing for earlier views. The next leader takes over once it holds requests from a majority, $f+1$ members counting itself, and starts from what they report:
\begin{enumerate}[label=(\alph*)]
  \item if any request carries a stored answer, it takes the one stored in the highest view and goes straight to the store step;
  \item otherwise, if any carries a ballot, it holds the latest ballot's output to a vote again, and members that already checked that output resend their earlier reply without a new model call;
  \item otherwise it runs the task itself.
\end{enumerate}

\begin{theorem}[One answer]
\label{thm:cft}
Under any timing and any number of crashes, every answer that reaches the client is the same answer.
\end{theorem}
\begin{proof}[Proof sketch]
An answer leaves a leader only after $f+1$ members hold it. Consider the first view $v$ in which an answer $x$ is released, and any later view $v' > v$. The leader of $v'$ took over with requests from $f+1$ members. Two majorities of $2f{+}1$ members share a member, and that member stored $x$ in view $v$ before asking for a change of leader, because afterwards it stores nothing for earlier views. By induction over the views between $v$ and $v'$, every answer stored in those views is $x$, so the highest stored answer reported to the leader of $v'$ is $x$, and it releases $x$ again. This is the argument of Paxos~\cite{lamport2001paxos}, with storing in the role of accepting.
\end{proof}

At most $f$ of the first $f + 1$ leaders can crash. With at most $f$ crashes, a timely network, and time limits no shorter than the fault-free steps they guard, the client therefore receives an answer within $f + 1$ views. The client may receive the same answer more than once and keeps the first. A live leader that is slower than the time limits can be replaced too; that is safe and costs time. For example, take $f = 1$ and the order A, B, C. A gets B's approval of output $x$, stores $x$ at B, releases it to the client, and crashes before its decided notice arrives. B's and C's time limits end. B holds its own request and C's, a majority. B's request carries the stored $x$, so B stores $x$ at C and releases $x$ again.

\paragraph{Cost.} Let $k_{ti}$ and $\kappa_{ti}$ be the price and time of member $i$'s check, at most those of a rejection with a full version, which is the form the planned cost assumes. Let $r_{ti}$ and $\rho_{ti}$ be the price and time of a ranking, and $L_v$ the leader of view $v$. Table~\ref{tab:cftmsgs} counts messages. In the normal case the protocol sends exactly as many messages as single-decree Paxos~\cite{lamport2001paxos}: the dispatch, five messages between the leader and each follower (ballot, reply, store, acknowledgement, decided notice), and the reply. But it runs the task once instead of $2f+1$ times. One pass of view $v$ with the amendment round costs $P_v = 6\,\Hsum(G,L_v) + 2\,\Ssum(G) + \mu(L_v,c_t)$, where versions sent between members account for $2\Ssum(G) - \Hsum(G,L_v)$. A change of leader adds at most one takeover request per member and one more pass. The exact cost of the normal case, an upper bound on the exact cost of the worst case, and the planned worst case are
\begin{align*}
C &= w_{tL} + \textstyle\sum_{i\ne L} k_{ti} + \sum_{i\in G} F(i) + 5\,\Hsum(G,L) + \mu(L,c_t) + K_t,\\
C_f &\le \textstyle\sum_{v=0}^{f} w_{tL_v} + (f{+}1)\sum_{i\in G}(k_{ti} + r_{ti}) + \sum_{i\in G}F(i)\\
&\quad + K_t + \textstyle\sum_{v=0}^{f} P_v + \sum_{v=1}^{f}\Hsum(G,L_v),\\
\Cplan_f &= \textstyle\sum_{i\in G}\bigl(w_{ti} + (f{+}1)(k_{ti} + r_{ti}) + F(i)\bigr)\\
&\quad + K_t + (f{+}1)\,\mu(L,c_t) + a\,\Hsum(G,L),
\end{align*}
with $a = 7n + 7f - 7 + 2(f{+}1)(n-1)$. The planned form follows from $\sum_v w_{tL_v} \le \sum_{i\in G} w_{ti}$, from $\Hsum(G,p) \le (n-2)\mu(p,L) + \Hsum(G,L)$ by the triangle inequality, which gives $\sum_{v=1}^{f}\Hsum(G,L_v) \le (n-2+f)\,\Hsum(G,L)$ for distinct later leaders, from $\Ssum(G) \le (n-1)\Hsum(G,L)$ (\S\ref{sec:model:cost}), and from $\mu(L_v,c_t) \le \mu(L_v,L) + \mu(L,c_t)$. It never falls below the exact cost and is separable once $L$ is fixed. If the leader forwards the versions with its ranking request instead of each member sending them to all, $P_v = 7\,\Hsum(G,L_v) + \mu(L_v,c_t)$, the coefficient becomes $8(n+f-1)$, and no member can lack a listed version when its author crashes mid-send.

\begin{table}[t]
\caption{Messages of propose, amend, rate, from dispatch to reply.}
\label{tab:cftmsgs}
\small
\begin{tabular}{@{}lrrr@{}}
\toprule
& $n{=}3$ & $n{=}5$ & $n{=}7$ \\
\midrule
Normal case, the vote passes: $6n-4$ & 14 & 26 & 38 \\
Amendment round: $n^2 + 6n - 5$ & 22 & 50 & 86 \\
\quad versions forwarded by the leader: $8n - 6$ & 18 & 34 & 50 \\
$f$ changes of leader (bound) & 43 & 148 & 341 \\
\quad versions forwarded (bound) & 35 & 100 & 197 \\
Paxos, single decree: $6n - 4$ & 14 & 26 & 38 \\
\bottomrule
\end{tabular}
\end{table}

The steps run one after another: the leader's run, the checks, in the worst case the rankings, then the store. With $L_L$ the largest latency between the leader and a follower, the normal case takes
\[
T = \setup + \lat(o,L) + e_{tL} + \max_{i \ne L}\bigl(2\lat(L,i) + \kappa_{ti}\bigr) + 2L_L + \lat(L,c_t).
\]
A view lasts at most $W$, the sum of its four time limits plus two hops. With $f$ changes of leader the answer arrives by $\setup + \max_i\lat(o,i) + (f+1)W + \max_i\lat(i,c_t)$.

\subsection{Byzantine tolerance: rank, then agree}
\label{sec:protocols:bft}

Members exchange signed outputs and each ranks all the outputs it holds. The committee then agrees, through PBFT, on a \emph{bundle} of signed rankings, and every member computes the result from the decided bundle by a fixed rule. The agreement is on which rankings count, a choice that faulty members cannot split. The rule bounds how far faulty rankings can move the result.

\input{fig_bft_flow}

\paragraph{Steps.} Figure~\ref{fig:bftflow} shows the message flow. The committee has $n = 3f + 1$ members.
\begin{enumerate}
  \item \emph{Dispatch} ($n$). The orchestrator sends each member the task, the committee and its keys, $f$, the order of primaries, and the time limits.
  \item \emph{Outputs} ($n(n-1)$). Each member runs the task and sends its output, signed over the task, the author, and the output's digest, to every other member. A faulty member may send its output to some members, to none, or late.
  \item \emph{Rankings} ($n-1$). Each member ranks the outputs it holds, its own included, in a second model call, and sends the signed ranking of digests to the primary. A member ranks once it holds all $n$ outputs, or $n-f$ when its output time limit ends, never fewer.
  \item \emph{Pre-prepare} ($n-1$). The primary sends a bundle of at least $2f+1$ signed rankings from distinct members, with a \emph{header} it signs: the task, the view, and the bundle's digest. It proposes when it holds all $n$ rankings or when its ranking time limit ends.
  \item \emph{Prepare} ($(n-1)^2$). A member that finds the bundle valid sends the primary's signed header to every other member.
  \item \emph{Commit} ($n(n-1)$). A member that holds the pre-prepare and $2f$ matching prepares sends a commit to every other member. A member that holds $2f+1$ matching commits has decided the bundle.
  \item \emph{Reply} ($n$). Each member computes the result and replies to the client. The client accepts $f+1$ equal replies.
\end{enumerate}
A bundle is \emph{valid} if it holds at least $2f+1$ rankings signed by distinct members and every signature verifies. The check is mechanical, so every correct member reaches the same verdict, and it needs no output text. A member that signed two different outputs is left out, and its two signatures prove it.

\paragraph{The rule.} The \emph{candidates} are the outputs listed in at least $f + 1$ rankings of the bundle, so that some correct member holds each one's text. Each ranking is cut down to the candidates, keeping its order, and a candidate it does not list is placed after the ones it lists. With $k$ rankings, a candidate's score is the \emph{upper median} of its places, the $(\lfloor k/2\rfloor + 1)$-th best, and the best score wins. Ties go to the candidate with the smallest hash of the decided bundle's digest joined with the candidate's digest. Under a correct primary, the bundle contains correct rankings that no faulty member has seen when it sends its own output and ranking, so a faulty member cannot shape its output to win ties.

\paragraph{Why prepare and commit are needed.} Checking the bundle catches a primary that breaks the rules. It does not catch a primary that sends two \emph{different valid} bundles to different members, for instance two choices of $2f+1$ rankings with different winners. Prepare prevents this: two different bundles cannot both be prepared in one view, because each needs $2f+1$ members and any two such groups share a correct member, which prepares only one bundle. Commit makes a decision survive a change of primary: once a correct member has decided, at least $f+1$ correct members are prepared, so the next primary must propose the same bundle again. Distributing every ranking to every member does not remove the commit step. The committee must agree on \emph{which} rankings count, and with $f = 1$ there are two valid bundles of the same four rankings with different winners, and two runs that a new primary cannot tell apart, in one of which a correct member decides each. Deciding after the prepare step would require $n \ge 5f - 1$ members once primaries may change~\cite{martin2006fast,kuznetsov2021revisiting}. With $3f+1$ members that holds only at $f = 1$.

\paragraph{Exposing a faulty primary.} Every prepare carries the header the primary signed. A member compares the digest in each prepare with the digest of the bundle it received. If the digest matches, the prepare is ordinary. A different digest under a valid signature of the primary means the primary signed two bundles in one view, and the two headers are proof that any member can check. A different digest without a valid signature of the primary proves the \emph{sender} faulty, by its own signature on the prepare. That prepare is ignored and the primary is not blamed, so a correct primary can never be framed. A signed header for an invalid bundle is proof as well. A member that holds a proof sends no further prepare or commit in that view, and attaches the proof to its view-change message. A member that receives a valid proof joins the change of primary at once, without waiting for its timer. Proofs cannot expose a primary that leaves rankings out, is slow, or sends a valid bundle to some members and nothing to others; the timers handle these cases.

\paragraph{Change of primary.} Members follow PBFT's view change. A view-change message carries the member's prepared bundle, if any, and its own signed ranking, so the next primary can form a bundle without new runs or rankings. A member joins a view change when its timer for the view ends, which doubles with each view, when $f+1$ members ask for later views, or when it receives a proof. Once the network is timely, at most $f$ primaries in a row are faulty.

\begin{table}[t]
\caption{Guarantees of rank, then agree, with at most $f$ faulty members and unforgeable signatures.}
\label{tab:bftguarantees}
\small
\begin{tabularx}{\columnwidth}{@{}lX@{}}
\toprule
Property & Statement and reason \\
\midrule
Agreement & Correct members never decide different bundles, under any timing (PBFT's agreement). \\
One result & Correct members compute the same result, and a client accepts one result. The rule, ties included, is a function of the bundle; $f+1$ equal replies include a correct one. \\
Termination & A decision comes once the network is timely for long enough. A correct primary holds at least $2f+1$ correct rankings. \\
Integrity & No output or ranking is forged or altered, and correct rankings are a majority of every bundle. \\
Bounded influence & Each candidate's score lies between its best and its worst place among the correct rankings in the bundle. A candidate every correct ranking puts first wins. \\
Accountability & Misconduct that splits correct members leaves signed proof: two outputs of one member, two headers of one primary for one view, or a header for an invalid bundle. A correct primary is never accused. \\
\bottomrule
\end{tabularx}
\end{table}

The upper median gives the bounded influence of Table~\ref{tab:bftguarantees}: with $k \ge 2f+1$ rankings, at most $f$ of them faulty, a candidate's score lies between its best and its worst correct place. A sum of places, as in a Borda count, has no such bound. With $n = 7$ and $f = 2$, five correct members rank X first and Y second, and two faulty members rank Y first and X last. The sums are 19 for X and 12 for Y, so the sum elects Y, while the median elects X.

\paragraph{What faulty members can still do.} Outputs and rankings are not sealed, so faulty members read correct outputs before sending their own. They can send a polished copy with a planted flaw, or text written to sway the models that rank. A faulty primary can leave out up to $f$ correct rankings of its choice. Since every author ranks its own output first, a faulty primary that ranks a correct author's output first and builds a bundle of $2f+1$ rankings that includes that author's can give the output the best score. The output is correct-authored, so the bound above still holds, but the faulty members chose it. Committees of $3f+2$ with bundles of $2f+2$ rankings would close this gap. We accept it to keep committees at $3f+1$. When correct members are split, $f$ faulty members decide between the correct choices; no rule prevents that. Finally, LLM rankers are known to favor their own generations~\cite{panickssery2024llm} and can be swayed~\cite{zheng2023judging}. With more than $f$ faulty members, none of these guarantees holds.

\paragraph{Cost.} The protocol sends $3n^2 - 1$ messages in the normal case (47, 146, and 299 for $n = 4, 7, 10$), against $2n^2$ for textbook PBFT (32, 98, 200). Each change of primary adds at most $3n(n-1)$, giving at most $3n^2 - 1 + 3fn(n-1)$ in all (83, 398, 1{,}109). With $r_{ti}$ the price of member $i$'s ranking run and $P$ the primary,
\begin{align*}
C &= \textstyle\sum_{i\in G}(w_{ti} + r_{ti} + F(i) + \mu(i,c_t)) + 6\,\Ssum(G) + \Hsum(G,P) + K_t,\\
\Cplan &= \textstyle\sum_{i\in G}(w_{ti} + r_{ti} + F(i) + \mu(i,c_t)) + (6n-5)\,\Hsum(G,P) + K_t,\\
C_f &\le \textstyle\sum_{i\in G}(\dots) + (6+6f)\,\Ssum(G) + \max_{p}\Hsum(G,p) + K_t,\\
\Cplan_f &= \textstyle\sum_{i\in G}(\dots) + (7+6f)(n-1)\,\Hsum(G,P) + K_t.
\end{align*}
Outputs and commits cost $2\Ssum(G)$ each, prepares $2\Ssum(G) - \Hsum(G,P)$, and rankings and the pre-prepare $\Hsum(G,P)$ each. A change of primary adds $6\Ssum(G)$. With $D$ the largest latency between two members, $L_P$ the largest between the primary and a member, and $r$ the longest ranking run, the normal case takes
\[
T = \setup + \max_i(\lat(o,i) + e_{ti}) + 3D + 2L_P + r + \max_i\lat(i,c_t).
\]
In the worst case, a member that lacks an output waits out its output time limit, and then either a correct primary waits out its ranking time limit, or $f$ faulty primaries in a row are replaced, the doubling timers adding $\theta(2^f - 1)$ for a view timeout $\theta$, plus four hops for the view change and the new view's phases.

\subsection{Pricing the protocols in the planner}
\label{sec:protocols:pricing}

Both protocols keep the structure that the search of \S\ref{sec:planning} relies on. With the leader fixed, the planned worst-case cost is $K_t$ plus one term per member. In propose, amend, rate, follower $i$ adds $w_{ti} + (f{+}1)(k_{ti} + r_{ti}) + F(i) + a\,\mu(L,i)$, with $a$ the coefficient above. In rank, then agree, member $i$ adds $w_{ti} + r_{ti} + F(i) + \mu(i,c_t) + (7+6f)(n-1)\,\mu(P,i)$. The latency bounds involve $D$, which the triangle inequality bounds by $2L_P$, and time limits fixed at dispatch, so we expect the caps of \S\ref{sec:planning:single} to carry over with other hop counts; this has not yet been worked out in detail. Two quantities are new: the price and time of a check and of a ranking, which quotes will have to carry beside those of a run. Under worst-case budgeting the protocols are expensive in time rather than in credits. A three-member CFT committee in one region, with 2\,ms links and a 500\,ms run, costs 29 credits in the normal case if checks are free, against 49 for Paxos, because only one member runs the task. Its worst-case bound for one change of leader is near 1.9\,s, because the replacement leader may have to run the task again (\S\ref{sec:eval:protocols}). Integrating these prices into the planner is ongoing; the planning experiments of \S\ref{sec:eval} use textbook prices.
```

---

## `fig_cft_flow.tex` (new)

New. Figure 1, the message flow of propose, amend, rate (three panels). Generated by `gen_flows.py`: edit the script, not this file.

### `fig_cft_flow.tex`, change 1 of 1

The whole file is new (lines 1–156). Its text is the final state below.

### Final state of `fig_cft_flow.tex`

```latex
% Generated by gen_flows.py (run: python3 gen_flows.py .); edit the script, not this file.
\begin{figure*}[t]
\centering
\begin{tikzpicture}[>={Stealth[length=1.6mm]},font=\scriptsize]
\useasboundingbox (-1.75,0.9) rectangle (15.640,-2.460);
\node[anchor=south,align=center,inner sep=1pt] at (0.590,0.18) {dispatch};
\node[anchor=south,align=center,inner sep=1pt] at (1.640,0.18) {run};
\node[anchor=south,align=center,inner sep=1pt] at (2.690,0.18) {ballot};
\node[anchor=south,align=center,inner sep=1pt] at (3.740,0.18) {check};
\node[anchor=south,align=center,inner sep=1pt] at (4.790,0.18) {approve};
\node[anchor=south,align=center,inner sep=1pt] at (5.970,0.18) {store};
\node[anchor=south,align=center,inner sep=1pt] at (7.150,0.18) {ack};
\node[anchor=south,align=center,inner sep=1pt] at (8.330,0.18) {\shortstack{answer,\\decided}};
\node[anchor=east,inner sep=2pt] at (-0.08,0.000) {orchestrator};
\draw[gray!55] (0,0.000) -- (8.920,0.000);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.460) {A (leader)};
\draw[gray!55] (0,-0.460) -- (8.920,-0.460);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.920) {B};
\draw[gray!55] (0,-0.920) -- (8.920,-0.920);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.380) {C};
\draw[gray!55] (0,-1.380) -- (8.920,-1.380);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.840) {client};
\draw[gray!55] (0,-1.840) -- (8.920,-1.840);
\draw[->] (0.040,0.000) -- (1.140,-0.460);
\draw[->] (0.040,0.000) -- (1.140,-0.920);
\draw[->] (0.040,0.000) -- (1.140,-1.380);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-0.460) {run};
\draw[->] (2.140,-0.460) -- (3.240,-0.920);
\draw[->] (2.140,-0.460) -- (3.240,-1.380);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-0.920) {check};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-1.380) {check};
\draw[->] (4.240,-0.920) -- (5.340,-0.460);
\draw[->] (4.240,-1.380) -- (5.340,-0.460);
\draw[->] (5.420,-0.460) -- (6.520,-0.920);
\draw[->] (5.420,-0.460) -- (6.520,-1.380);
\draw[->] (6.600,-0.920) -- (7.700,-0.460);
\draw[->] (6.600,-1.380) -- (7.700,-0.460);
\draw[->] (7.780,-0.460) -- (8.880,-1.840);
\draw[->] (7.780,-0.460) -- (8.880,-0.920);
\draw[->] (7.780,-0.460) -- (8.880,-1.380);
\node[anchor=north west,inner sep=0pt,font=\footnotesize] at (-1.55,-2.060) {(a) the vote passes};
\end{tikzpicture}
\par\medskip
\centering
\begin{tikzpicture}[>={Stealth[length=1.6mm]},font=\scriptsize]
\useasboundingbox (-1.75,0.9) rectangle (15.640,-2.460);
\node[anchor=south,align=center,inner sep=1pt] at (0.590,0.18) {dispatch};
\node[anchor=south,align=center,inner sep=1pt] at (1.640,0.18) {run};
\node[anchor=south,align=center,inner sep=1pt] at (2.690,0.18) {ballot};
\node[anchor=south,align=center,inner sep=1pt] at (3.740,0.18) {check};
\node[anchor=south,align=center,inner sep=1pt] at (4.790,0.18) {reject};
\node[anchor=south,align=center,inner sep=1pt] at (5.970,0.18) {versions};
\node[anchor=south,align=center,inner sep=1pt] at (7.150,0.18) {\shortstack{ranking\\request}};
\node[anchor=south,align=center,inner sep=1pt] at (8.200,0.18) {rank};
\node[anchor=south,align=center,inner sep=1pt] at (9.250,0.18) {rankings};
\node[anchor=south,align=center,inner sep=1pt] at (10.430,0.18) {store};
\node[anchor=south,align=center,inner sep=1pt] at (11.610,0.18) {ack};
\node[anchor=south,align=center,inner sep=1pt] at (12.790,0.18) {\shortstack{answer,\\decided}};
\node[anchor=east,inner sep=2pt] at (-0.08,0.000) {orchestrator};
\draw[gray!55] (0,0.000) -- (13.380,0.000);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.460) {A (leader)};
\draw[gray!55] (0,-0.460) -- (13.380,-0.460);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.920) {B};
\draw[gray!55] (0,-0.920) -- (13.380,-0.920);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.380) {C};
\draw[gray!55] (0,-1.380) -- (13.380,-1.380);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.840) {client};
\draw[gray!55] (0,-1.840) -- (13.380,-1.840);
\draw[->] (0.040,0.000) -- (1.140,-0.460);
\draw[->] (0.040,0.000) -- (1.140,-0.920);
\draw[->] (0.040,0.000) -- (1.140,-1.380);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-0.460) {run};
\draw[->] (2.140,-0.460) -- (3.240,-0.920);
\draw[->] (2.140,-0.460) -- (3.240,-1.380);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-0.920) {check};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-1.380) {check};
\draw[->] (4.240,-0.920) -- (5.340,-0.460);
\draw[->] (4.240,-1.380) -- (5.340,-0.460);
\draw[->] (5.420,-0.920) -- (6.520,-0.460);
\draw[->] (5.420,-0.920) -- (6.520,-1.380);
\draw[->] (5.420,-1.380) -- (6.520,-0.460);
\draw[->] (5.420,-1.380) -- (6.520,-0.920);
\draw[->] (6.600,-0.460) -- (7.700,-0.920);
\draw[->] (6.600,-0.460) -- (7.700,-1.380);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (8.200,-0.460) {rank};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (8.200,-0.920) {rank};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (8.200,-1.380) {rank};
\draw[->] (8.700,-0.920) -- (9.800,-0.460);
\draw[->] (8.700,-1.380) -- (9.800,-0.460);
\draw[->] (9.880,-0.460) -- (10.980,-0.920);
\draw[->] (9.880,-0.460) -- (10.980,-1.380);
\draw[->] (11.060,-0.920) -- (12.160,-0.460);
\draw[->] (11.060,-1.380) -- (12.160,-0.460);
\draw[->] (12.240,-0.460) -- (13.340,-1.840);
\draw[->] (12.240,-0.460) -- (13.340,-0.920);
\draw[->] (12.240,-0.460) -- (13.340,-1.380);
\node[anchor=north west,inner sep=0pt,font=\footnotesize] at (-1.55,-2.060) {(b) both followers reject: the amendment round};
\end{tikzpicture}
\par\medskip
\centering
\begin{tikzpicture}[>={Stealth[length=1.6mm]},font=\scriptsize]
\useasboundingbox (-1.75,0.9) rectangle (15.640,-2.460);
\node[anchor=south,align=center,inner sep=1pt] at (0.590,0.18) {dispatch};
\node[anchor=south,align=center,inner sep=1pt] at (1.640,0.18) {run};
\node[anchor=south,align=center,inner sep=1pt] at (2.690,0.18) {ballot};
\node[anchor=south,align=center,inner sep=1pt] at (3.740,0.18) {check};
\node[anchor=south,align=center,inner sep=1pt] at (4.790,0.18) {approve};
\node[anchor=south,align=center,inner sep=1pt] at (5.970,0.18) {store};
\node[anchor=south,align=center,inner sep=1pt] at (7.150,0.18) {ack};
\node[anchor=south,align=center,inner sep=1pt] at (8.330,0.18) {answer};
\node[anchor=south,align=center,inner sep=1pt] at (9.395,0.18) {\shortstack{A\\crashes}};
\node[anchor=south,align=center,inner sep=1pt] at (10.345,0.18) {\shortstack{time\\limits}};
\node[anchor=south,align=center,inner sep=1pt] at (11.410,0.18) {\shortstack{takeover\\request}};
\node[anchor=south,align=center,inner sep=1pt] at (12.590,0.18) {\shortstack{store\\(view 1)}};
\node[anchor=south,align=center,inner sep=1pt] at (13.770,0.18) {ack};
\node[anchor=south,align=center,inner sep=1pt] at (14.950,0.18) {\shortstack{answer,\\decided}};
\node[anchor=east,inner sep=2pt] at (-0.08,0.000) {orchestrator};
\draw[gray!55] (0,0.000) -- (15.540,0.000);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.460) {A (leader)};
\draw[gray!55] (0,-0.460) -- (9.395,-0.460);
\draw[gray!55,densely dotted] (9.395,-0.460) -- (15.540,-0.460);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.920) {B};
\draw[gray!55] (0,-0.920) -- (15.540,-0.920);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.380) {C};
\draw[gray!55] (0,-1.380) -- (15.540,-1.380);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.840) {client};
\draw[gray!55] (0,-1.840) -- (15.540,-1.840);
\draw[->] (0.040,0.000) -- (1.140,-0.460);
\draw[->] (0.040,0.000) -- (1.140,-0.920);
\draw[->] (0.040,0.000) -- (1.140,-1.380);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-0.460) {run};
\draw[->] (2.140,-0.460) -- (3.240,-0.920);
\draw[->] (2.140,-0.460) -- (3.240,-1.380);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-0.920) {check};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-1.380) {check};
\draw[->] (4.240,-0.920) -- (5.340,-0.460);
\draw[->] (4.240,-1.380) -- (5.340,-0.460);
\draw[->] (5.420,-0.460) -- (6.520,-0.920);
\draw[->] (5.420,-0.460) -- (6.520,-1.380);
\draw[->] (6.600,-0.920) -- (7.700,-0.460);
\draw[->] (7.780,-0.460) -- (8.880,-1.840);
\node[red!75!black,font=\normalsize\bfseries] at (9.395,-0.460) {$\times$};
\node[draw,circle,inner sep=0pt,minimum size=2.2mm,fill=white] (t2x1034) at (10.345,-0.920) {};
\draw (10.345,-0.920) -- ++(0,0.08) (10.345,-0.920) -- ++(0.06,0);
\node[draw,circle,inner sep=0pt,minimum size=2.2mm,fill=white] (t3x1034) at (10.345,-1.380) {};
\draw (10.345,-1.380) -- ++(0,0.08) (10.345,-1.380) -- ++(0.06,0);
\draw[->] (10.860,-1.380) -- (11.960,-0.920);
\draw[->] (12.040,-0.920) -- (13.140,-1.380);
\draw[->] (13.220,-1.380) -- (14.320,-0.920);
\draw[->] (14.400,-0.920) -- (15.500,-1.840);
\draw[->] (14.400,-0.920) -- (15.500,-1.380);
\node[anchor=north west,inner sep=0pt,font=\footnotesize] at (-1.55,-2.060) {(c) A crashes after releasing its answer; B takes over};
\end{tikzpicture}
\caption{Message flow of propose, amend, rate with $f = 1$ (three members). Grey boxes are model calls; completion notices to the orchestrator are omitted. (a) The leader's output is approved: 14 messages, as many as single-decree Paxos, but one run instead of three. (b) Both followers reject; each sends its version to the other members, and every member ranks the versions: 22 messages. (c) A stores its answer at B, releases it, and crashes before its decided notice. B and C's time limits end; B holds its own takeover request and C's, a majority, finds the stored answer, stores it again in view 1, and releases the same answer.}
\label{fig:cftflow}
\end{figure*}
```

---

## `fig_bft_flow.tex` (new)

New. Figure 2, the message flow of rank, then agree (two panels). Generated by `gen_flows.py`: edit the script, not this file.

### `fig_bft_flow.tex`, change 1 of 1

The whole file is new (lines 1–180). Its text is the final state below.

### Final state of `fig_bft_flow.tex`

```latex
% Generated by gen_flows.py (run: python3 gen_flows.py .); edit the script, not this file.
\begin{figure*}[t]
\centering
\begin{tikzpicture}[>={Stealth[length=1.6mm]},font=\scriptsize]
\useasboundingbox (-1.75,0.9) rectangle (13.280,-2.920);
\node[anchor=south,align=center,inner sep=1pt] at (0.590,0.18) {dispatch};
\node[anchor=south,align=center,inner sep=1pt] at (1.640,0.18) {run};
\node[anchor=south,align=center,inner sep=1pt] at (2.690,0.18) {outputs};
\node[anchor=south,align=center,inner sep=1pt] at (3.740,0.18) {rank};
\node[anchor=south,align=center,inner sep=1pt] at (4.790,0.18) {rankings};
\node[anchor=south,align=center,inner sep=1pt] at (5.970,0.18) {\shortstack{pre-\\prepare}};
\node[anchor=south,align=center,inner sep=1pt] at (7.150,0.18) {prepare};
\node[anchor=south,align=center,inner sep=1pt] at (8.330,0.18) {commit};
\node[anchor=south,align=center,inner sep=1pt] at (9.510,0.18) {reply};
\node[anchor=east,inner sep=2pt] at (-0.08,0.000) {orchestrator};
\draw[gray!55] (0,0.000) -- (10.100,0.000);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.460) {1 (primary)};
\draw[gray!55] (0,-0.460) -- (10.100,-0.460);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.920) {2};
\draw[gray!55] (0,-0.920) -- (10.100,-0.920);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.380) {3};
\draw[gray!55] (0,-1.380) -- (10.100,-1.380);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.840) {4};
\draw[gray!55] (0,-1.840) -- (10.100,-1.840);
\node[anchor=east,inner sep=2pt] at (-0.08,-2.300) {client};
\draw[gray!55] (0,-2.300) -- (10.100,-2.300);
\draw[->] (0.040,0.000) -- (1.140,-0.460);
\draw[->] (0.040,0.000) -- (1.140,-0.920);
\draw[->] (0.040,0.000) -- (1.140,-1.380);
\draw[->] (0.040,0.000) -- (1.140,-1.840);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-0.460) {run};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-0.920) {run};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-1.380) {run};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-1.840) {run};
\draw[->] (2.140,-0.460) -- (3.240,-0.920);
\draw[->] (2.140,-0.460) -- (3.240,-1.380);
\draw[->] (2.140,-0.460) -- (3.240,-1.840);
\draw[->] (2.140,-0.920) -- (3.240,-0.460);
\draw[->] (2.140,-0.920) -- (3.240,-1.380);
\draw[->] (2.140,-0.920) -- (3.240,-1.840);
\draw[->] (2.140,-1.380) -- (3.240,-0.460);
\draw[->] (2.140,-1.380) -- (3.240,-0.920);
\draw[->] (2.140,-1.380) -- (3.240,-1.840);
\draw[->] (2.140,-1.840) -- (3.240,-0.460);
\draw[->] (2.140,-1.840) -- (3.240,-0.920);
\draw[->] (2.140,-1.840) -- (3.240,-1.380);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-0.460) {rank};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-0.920) {rank};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-1.380) {rank};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (3.740,-1.840) {rank};
\draw[->] (4.240,-0.920) -- (5.340,-0.460);
\draw[->] (4.240,-1.380) -- (5.340,-0.460);
\draw[->] (4.240,-1.840) -- (5.340,-0.460);
\draw[->] (5.420,-0.460) -- (6.520,-0.920);
\draw[->] (5.420,-0.460) -- (6.520,-1.380);
\draw[->] (5.420,-0.460) -- (6.520,-1.840);
\draw[->] (6.600,-0.920) -- (7.700,-0.460);
\draw[->] (6.600,-0.920) -- (7.700,-1.380);
\draw[->] (6.600,-0.920) -- (7.700,-1.840);
\draw[->] (6.600,-1.380) -- (7.700,-0.460);
\draw[->] (6.600,-1.380) -- (7.700,-0.920);
\draw[->] (6.600,-1.380) -- (7.700,-1.840);
\draw[->] (6.600,-1.840) -- (7.700,-0.460);
\draw[->] (6.600,-1.840) -- (7.700,-0.920);
\draw[->] (6.600,-1.840) -- (7.700,-1.380);
\draw[->] (7.780,-0.460) -- (8.880,-0.920);
\draw[->] (7.780,-0.460) -- (8.880,-1.380);
\draw[->] (7.780,-0.460) -- (8.880,-1.840);
\draw[->] (7.780,-0.920) -- (8.880,-0.460);
\draw[->] (7.780,-0.920) -- (8.880,-1.380);
\draw[->] (7.780,-0.920) -- (8.880,-1.840);
\draw[->] (7.780,-1.380) -- (8.880,-0.460);
\draw[->] (7.780,-1.380) -- (8.880,-0.920);
\draw[->] (7.780,-1.380) -- (8.880,-1.840);
\draw[->] (7.780,-1.840) -- (8.880,-0.460);
\draw[->] (7.780,-1.840) -- (8.880,-0.920);
\draw[->] (7.780,-1.840) -- (8.880,-1.380);
\draw[->] (8.960,-0.460) -- (10.060,-2.300);
\draw[->] (8.960,-0.920) -- (10.060,-2.300);
\draw[->] (8.960,-1.380) -- (10.060,-2.300);
\draw[->] (8.960,-1.840) -- (10.060,-2.300);
\node[anchor=north west,inner sep=0pt,font=\footnotesize] at (-1.55,-2.520) {(a) normal case};
\end{tikzpicture}
\par\medskip
\centering
\begin{tikzpicture}[>={Stealth[length=1.6mm]},font=\scriptsize]
\useasboundingbox (-1.75,0.9) rectangle (13.280,-2.920);
\node[anchor=south,align=center,inner sep=1pt] at (0.590,0.18) {dispatch};
\node[anchor=south,align=center,inner sep=1pt] at (1.640,0.18) {run};
\node[anchor=south,align=center,inner sep=1pt] at (2.690,0.18) {outputs};
\node[anchor=south,align=center,inner sep=1pt] at (3.755,0.18) {\shortstack{1\\crashes}};
\node[anchor=south,align=center,inner sep=1pt] at (4.690,0.18) {rank};
\node[anchor=south,align=center,inner sep=1pt] at (5.740,0.18) {rankings};
\node[anchor=south,align=center,inner sep=1pt] at (6.805,0.18) {\shortstack{view\\timers}};
\node[anchor=south,align=center,inner sep=1pt] at (7.870,0.18) {\shortstack{view-\\change}};
\node[anchor=south,align=center,inner sep=1pt] at (9.050,0.18) {\shortstack{new-view\\(2 leads)}};
\node[anchor=south,align=center,inner sep=1pt] at (10.230,0.18) {prepare};
\node[anchor=south,align=center,inner sep=1pt] at (11.410,0.18) {commit};
\node[anchor=south,align=center,inner sep=1pt] at (12.590,0.18) {reply};
\node[anchor=east,inner sep=2pt] at (-0.08,0.000) {orchestrator};
\draw[gray!55] (0,0.000) -- (13.180,0.000);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.460) {1 (primary)};
\draw[gray!55] (0,-0.460) -- (3.755,-0.460);
\draw[gray!55,densely dotted] (3.755,-0.460) -- (13.180,-0.460);
\node[anchor=east,inner sep=2pt] at (-0.08,-0.920) {2};
\draw[gray!55] (0,-0.920) -- (13.180,-0.920);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.380) {3};
\draw[gray!55] (0,-1.380) -- (13.180,-1.380);
\node[anchor=east,inner sep=2pt] at (-0.08,-1.840) {4};
\draw[gray!55] (0,-1.840) -- (13.180,-1.840);
\node[anchor=east,inner sep=2pt] at (-0.08,-2.300) {client};
\draw[gray!55] (0,-2.300) -- (13.180,-2.300);
\draw[->] (0.040,0.000) -- (1.140,-0.460);
\draw[->] (0.040,0.000) -- (1.140,-0.920);
\draw[->] (0.040,0.000) -- (1.140,-1.380);
\draw[->] (0.040,0.000) -- (1.140,-1.840);
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-0.460) {run};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-0.920) {run};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-1.380) {run};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (1.640,-1.840) {run};
\draw[->] (2.140,-0.460) -- (3.240,-0.920);
\draw[->] (2.140,-0.460) -- (3.240,-1.380);
\draw[->] (2.140,-0.460) -- (3.240,-1.840);
\draw[->] (2.140,-0.920) -- (3.240,-0.460);
\draw[->] (2.140,-0.920) -- (3.240,-1.380);
\draw[->] (2.140,-0.920) -- (3.240,-1.840);
\draw[->] (2.140,-1.380) -- (3.240,-0.460);
\draw[->] (2.140,-1.380) -- (3.240,-0.920);
\draw[->] (2.140,-1.380) -- (3.240,-1.840);
\draw[->] (2.140,-1.840) -- (3.240,-0.460);
\draw[->] (2.140,-1.840) -- (3.240,-0.920);
\draw[->] (2.140,-1.840) -- (3.240,-1.380);
\node[red!75!black,font=\normalsize\bfseries] at (3.755,-0.460) {$\times$};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (4.690,-0.920) {rank};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (4.690,-1.380) {rank};
\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,minimum width=7.6mm,inner sep=0pt,font=\tiny] at (4.690,-1.840) {rank};
\draw[->,gray,densely dashed] (5.190,-0.920) -- (6.290,-0.460);
\draw[->,gray,densely dashed] (5.190,-1.380) -- (6.290,-0.460);
\draw[->,gray,densely dashed] (5.190,-1.840) -- (6.290,-0.460);
\node[draw,circle,inner sep=0pt,minimum size=2.2mm,fill=white] (t2x680) at (6.805,-0.920) {};
\draw (6.805,-0.920) -- ++(0,0.08) (6.805,-0.920) -- ++(0.06,0);
\node[draw,circle,inner sep=0pt,minimum size=2.2mm,fill=white] (t3x680) at (6.805,-1.380) {};
\draw (6.805,-1.380) -- ++(0,0.08) (6.805,-1.380) -- ++(0.06,0);
\node[draw,circle,inner sep=0pt,minimum size=2.2mm,fill=white] (t4x680) at (6.805,-1.840) {};
\draw (6.805,-1.840) -- ++(0,0.08) (6.805,-1.840) -- ++(0.06,0);
\draw[->,gray,densely dashed] (7.320,-0.920) -- (8.420,-0.460);
\draw[->] (7.320,-0.920) -- (8.420,-1.380);
\draw[->] (7.320,-0.920) -- (8.420,-1.840);
\draw[->,gray,densely dashed] (7.320,-1.380) -- (8.420,-0.460);
\draw[->] (7.320,-1.380) -- (8.420,-0.920);
\draw[->] (7.320,-1.380) -- (8.420,-1.840);
\draw[->,gray,densely dashed] (7.320,-1.840) -- (8.420,-0.460);
\draw[->] (7.320,-1.840) -- (8.420,-0.920);
\draw[->] (7.320,-1.840) -- (8.420,-1.380);
\draw[->,gray,densely dashed] (8.500,-0.920) -- (9.600,-0.460);
\draw[->] (8.500,-0.920) -- (9.600,-1.380);
\draw[->] (8.500,-0.920) -- (9.600,-1.840);
\draw[->,gray,densely dashed] (9.680,-1.380) -- (10.780,-0.460);
\draw[->] (9.680,-1.380) -- (10.780,-0.920);
\draw[->] (9.680,-1.380) -- (10.780,-1.840);
\draw[->,gray,densely dashed] (9.680,-1.840) -- (10.780,-0.460);
\draw[->] (9.680,-1.840) -- (10.780,-0.920);
\draw[->] (9.680,-1.840) -- (10.780,-1.380);
\draw[->,gray,densely dashed] (10.860,-0.920) -- (11.960,-0.460);
\draw[->] (10.860,-0.920) -- (11.960,-1.380);
\draw[->] (10.860,-0.920) -- (11.960,-1.840);
\draw[->,gray,densely dashed] (10.860,-1.380) -- (11.960,-0.460);
\draw[->] (10.860,-1.380) -- (11.960,-0.920);
\draw[->] (10.860,-1.380) -- (11.960,-1.840);
\draw[->,gray,densely dashed] (10.860,-1.840) -- (11.960,-0.460);
\draw[->] (10.860,-1.840) -- (11.960,-0.920);
\draw[->] (10.860,-1.840) -- (11.960,-1.380);
\draw[->] (12.040,-0.920) -- (13.140,-2.300);
\draw[->] (12.040,-1.380) -- (13.140,-2.300);
\draw[->] (12.040,-1.840) -- (13.140,-2.300);
\node[anchor=north west,inner sep=0pt,font=\footnotesize] at (-1.55,-2.520) {(b) the primary crashes; member 2 leads view 1};
\end{tikzpicture}
\caption{Message flow of rank, then agree with $f = 1$ (four members). Grey boxes are model calls; completion notices are omitted. (a) Normal case: outputs go to every member, rankings to the primary, and PBFT's pre-prepare, prepare, and commit decide a bundle of rankings: 47 messages. (b) The primary crashes after sending its output. The others' view timers end, they exchange view-change messages, which carry their rankings, and member 2, the next primary, proposes the bundle in its new-view message; dashed arrows go to the crashed member.}
\label{fig:bftflow}
\end{figure*}
```

---

## `sec_eval.tex` (modified)

The original listed metrics and benchmarks for a planned evaluation. It now reports the simulator experiments: plan quality, planning time, regions and latency estimates, and the agreement protocols, then the limitations of this evaluation. The benchmark list moves to future work in `sec_conc.tex`.

### `sec_eval.tex`, change 1 of 7

Original line 1 → final lines 1–2.

**Original**

```latex
\section{Experimental Evaluation}
```

**Final**

```latex
\section{Evaluation}
\label{sec:eval}
```

### `sec_eval.tex`, change 2 of 7

Final line 4 added, after original line 2.

**Final**

```latex
We evaluate four questions. How close are bounded plans to optimal (\S\ref{sec:eval:quality})? How long does planning take as the pool grows (\S\ref{sec:eval:time})? How do derived regions and the conservative latency estimate behave (\S\ref{sec:eval:regions})? And do the agreement protocols decide when correct outputs differ and members lie, and at what cost (\S\ref{sec:eval:protocols})?
```

### `sec_eval.tex`, change 3 of 7

Original lines 4–12 → final line 6.

**Original**

```latex
\begin{itemize}
  \item \textbf{Latency}: P50/P95/P99 end-to-end task latency, broken down by trust regime (trusted vs.\ CFT vs.\ BFT) to show the overhead multiplier from \S\ref{sec:consensus-overhead} empirically, and by whether intra-group co-location (the BFT point in \S\ref{sec:consensus-overhead}) was respected.
  \item \textbf{Throughput}: sustained tasks/second the system can admit before rejection rate crosses a threshold, as a function of pool size, skill-diversity, and mix of trust requirements.
  \item \textbf{Cost efficiency}: total cost per successfully completed task, and specifically the ``redundancy tax'' — cost ratio of CFT/BFT service vs.\ trusted-equivalent, to quantify the price of fault tolerance under this model.
  \item \textbf{Reliability realized vs.\ assumed}: empirically measured correctness rate of completed tasks vs.\ the $p_{\min}$/$f$ the client asked for — validates whether Layer 3's estimates and Layer 1's quorum sizing are well-calibrated (not just theoretically sound but actually delivering the promised guarantee under simulated agent failure/Byzantine injection).
  \item \textbf{Fairness / utilization balance}: distribution of load across agents (Gini coefficient or Jain's fairness index over $\Capacity$ utilization) — useful to catch a scheduler that is ``optimal'' on the stated objective but pathologically concentrates load on a few cheap agents.
  \item \textbf{Approximation gap}: for small enough instances, compare the online hybrid's objective value against an offline-optimal ILP solve on the same instance, to empirically validate the competitive-ratio claims from \S\ref{sec:pseudocode}.
  \item \textbf{Adaptation speed}: how quickly Layer 3's estimates converge after (a) a new agent joins with no history, and (b) an existing agent's behavior degrades or turns adversarial mid-simulation — the metric that substantiates the ``dynamic trust reassessment'' claim in \S\ref{sec:layer3}.
\end{itemize}
```

**Final**

```latex
\paragraph{Setup.} The planner solves~\eqref{eq:ilp} with SCIP~10. It does not yet price our protocols (\S\ref{sec:protocols:pricing}). In the terms of \S\ref{sec:model:cost}, it prices the normal case of textbook protocols in which every member runs the task: a CFT committee as single-decree Paxos~\cite{lamport2001paxos}, with $\alpha = 5$, $\beta = 0$, $h = 4$, and the leader replying; a BFT committee as PBFT~\cite{castro1999practical}, with $\alpha = 0$, $\beta = 4$, $h = 5$, and every member replying. Plans are executed in a discrete-event simulator in virtual time. Messages travel over the link table's latencies, and a fault script can crash members, delay, drop, or duplicate messages, partition links, or make members lie. An optional seeded latency model draws response times from node profiles. Simulated LLM members produce outputs of known correctness. In the math and code workloads, correct members write the same correct result in different ways, as different models would. A simulated correct ranker places its own output first, then the outputs that are correct, then the rest, so it judges others perfectly but favors itself. Planning instances are generated. Small batches have six agents and one to three tasks, with hand-made regions or regions derived from locations. Large batches for timing have 100 to 5{,}000 agents, either on 6 to 12 generated regions or, for derived regions, at twelve sites of uneven size plus 2\% isolated agents. Each large case was timed once on a shared machine.
```

### `sec_eval.tex`, change 4 of 7

Final lines 8–9 added, after original line 13.

**Final**

```latex
\subsection{Plan quality}
\label{sec:eval:quality}
```

### `sec_eval.tex`, change 5 of 7

Final line 11 added, after original line 14.

**Final**

```latex
Table~\ref{tab:quality} compares the bounded search with the exact optimum, obtained by enumeration, on small batches. The per-task search (Algorithm~\ref{alg:single}) found each task's cheapest committee in every one of 1{,}871 cases, and an earlier check against brute force agreed on all 689 single-task cases. No invalid plan was returned, and \textsc{Infeasible} was never reported for a feasible batch. Between 90\% and 96\% of the bounded plans were optimal, and the mean cost was 0.5--1.1\% above the optimum. Fewer regions leave fewer alternatives: with one region about 85\% of plans were optimal. Both parts of the pool are needed. Without the greedy committees, 13 of the 178 feasible batches got no plan. With only the greedy committees, 12 fewer plans were optimal.
```

### `sec_eval.tex`, change 6 of 7

Original line 16 → final lines 13–26.

**Original**

```latex
Benchmarks:
```

**Final**

```latex
\begin{table}[t]
\caption{Bounded search against the exact optimum on small batches.}
\label{tab:quality}
\footnotesize
\begin{tabular}{@{}lrrrr@{}}
\toprule
Regions & \makecell[r]{Cheapest\\committee} & \makecell[r]{Feasible\\planned} & \makecell[r]{Plans\\optimal} & \makecell[r]{Cost / opt.\\mean, worst} \\
\midrule
hand-made, 3 & 618/618 & 177/178 & 94\% & 1.005, 1.21 \\
derived, 150\,km & 632/632 & 183/183 & 96\% & 1.007, 1.63 \\
derived, 1{,}500\,km & 621/621 & 181/181 & 90\% & 1.011, 1.63 \\
\bottomrule
\end{tabular}
\end{table}
```

### `sec_eval.tex`, change 7 of 7

Original lines 18–20 → final lines 28–129.

**Original**

```latex
(1) \emph{Deterministic benchmarks}: SQuAD~\cite{rajpurkar2016squad}, TriviaQA~\cite{joshi2017triviaqa}, Natural Questions~\cite{kwiatkowski2019natural}, GSM8K~\cite{cobbe2021training}, MATH~\cite{hendrycks2measuring}, HotpotQA~\cite{yang2018hotpotqa}, and LogiQA~\cite{liu2021logiqa}. These benchmarks have ground-truth answers and are evaluated using Exact Match (EM), the percentage of predictions that exactly match the ground truth, and the F1 score, which gives partial credit for overlapping tokens.
(2) \emph{Efficiency-oriented benchmarks} evaluate code solutions beyond correctness, measuring runtime and memory efficiency: BigO(Bench)~\cite{chambon2025bigo}, EvalPerf~\cite{liu2024evaluating}, EffiBench~\cite{huang2024effibench}, Mercury~\cite{du2024mercury}, COFFE~\cite{peng2025coffe}, and PIE~\cite{shypulalearning}. Their metrics, including stress tests on large inputs, relative efficiency, and instruction counts, distinguish solutions of different algorithmic complexity (e.g., $O(n^2)$ vs.\ $O(n\log n)$).
(3) \emph{Open-ended benchmarks} target generative tasks with multiple valid outputs~\cite{godfrey1999benchmarking,erdweg2015evaluating}: MT-Bench~\cite{bai2024mt}, Chatbot Arena~\cite{chiang2024chatbot}, UserSumBench~\cite{wang2024usersumbench}, SynthSimpliEval~\cite{liu2025evaluation}, SODA~\cite{mendoncca2024soda}, and ToQB~\cite{yim2024task}. Evaluation is multi-dimensional, covering faithfulness to the source, coherence and fluency, relevance and informativeness, and conciseness.
```

**Final**

```latex
Routing pairwise messages through the primary (\S\ref{sec:model:cost}) costs little in plan quality. On 258 feasible small batches with CFT and BFT tasks, plans chosen by planned cost had exact costs 0.1\% above the smallest possible exact cost on average and 7.5\% above at worst. The planned cost overstated the exact cost of the same plan by 1.5\% on average and 20\% at worst, and by 12--21\% over whole plans at scale. That overstatement is the price of a budget check that is always safe.

\subsection{Planning time}
\label{sec:eval:time}

Table~\ref{tab:time} gives the bounded search's time, including the solver and the validator, on batches with $10^{10}$ to $10^{24}$ possible committees. With few regions, building the pools takes under a second, and most of the time goes to checks that touch every quote, such as eligibility. Time grows roughly linearly with the number of quotes (tasks times agents). Beyond that, the number of regions drives the time. With many regions the deadline caps dominate: in the 34-region case they took 83\% of generation time, with 2{,}260 runs of the deadline step at 23 caps each on average. The two prunings of \S\ref{sec:planning:single} cut a greedy plan for 10{,}000 agents and 200 tasks under binding deadlines from 45.5\,s to 1.5\,s, with identical single-task optima. Binding deadlines now cost about twice the loose-deadline time, against about 70 times before. Choosing the lexicographically first optimum adds 0.1--0.4\,s, and assigning regions at most 0.3\,s, at 1{,}000 to 5{,}000 agents.

\begin{table}[t]
\caption{Bounded planning time. ``Binding'': deadlines that exclude the cheapest committees.}
\label{tab:time}
\small
\begin{tabular}{@{}lrrr@{}}
\toprule
Agents, tasks, $f$ & Regions & Loose & Binding \\
\midrule
100, 10, 2 & 6 & 0.1\,s & -- \\
1{,}000, 50, 3 & 8 & 1.4\,s & 1.9\,s \\
2{,}000, 100, 2 & 10 & 4.6\,s & -- \\
5{,}000, 100, 2 & 12 & 9.0\,s & 11.3\,s \\
1{,}000, 50, 3 & 34 (26 single-agent) & 3.8\,s & 10.1\,s \\
5{,}000, 100, 2 & 35 (3{,}000\,km limit) & 18.1\,s & 30.3\,s \\
5{,}000, 100, 2 & 119 (105 single-agent) & 115\,s & $>$5\,min \\
\bottomrule
\end{tabular}
\end{table}

The integer program over the pool is usually quick, but not always. On 17 batches of 1{,}000 to 5{,}000 agents, with pools of about 600 to 1{,}800 committees, SCIP solved 15 in 0.2 to 24.6\,s, most within a few seconds. Two reached its 30\,s limit. Their plans were then not accepted, because a bounded plan that is not proven best over its pool is reported as unresolved, although they were within 0.05\% and 0.19\% of the pool's lower bound.

\subsection{Regions and latency estimates}
\label{sec:eval:regions}

\begin{table}[t]
\caption{Regions derived by clustering (12 sites plus 2\% isolated agents).}
\label{tab:regions}
\small
\begin{tabular}{@{}rrlrr@{}}
\toprule
Agents & Limit & \makecell[l]{Regions\\(single-agent)} & \makecell[r]{Largest latency\\overstatement} & Time \\
\midrule
1{,}000 & 50\,km & 50 (22) & 1\,ms & 1.1\,s \\
1{,}000 & 150\,km & 33 (21) & 2\,ms & 0.9\,s \\
1{,}000 & 500\,km & 28 (15) & 7\,ms & 0.8\,s \\
5{,}000 & 150\,km & 103 (83) & 2\,ms & 11.3\,s \\
5{,}000 & 500\,km & 63 (26) & 9\,ms & 9.6\,s \\
\bottomrule
\end{tabular}
\end{table}

\paragraph{Derived regions.} Table~\ref{tab:regions} shows the regions derived from agent locations. At 150\,km the twelve sites were recovered exactly. Every other region holds one or two isolated agents, and these single-agent regions inflate the region count and, with it, the planning time of Table~\ref{tab:time}. On the example scenarios, derived regions changed no plan's status and no committee, and costs were equal or 3 credits higher.

\paragraph{Deadlines under random response times.} The latency estimate (\S\ref{sec:model:cost}) assumes the slowest member. Table~\ref{tab:deadline} executes plans 2{,}000 times each with response times drawn from node profiles, quotes taken at each node's 90th percentile, and agreement simulated by counting identical results. The observed miss rates match the order-statistic predictions. A committee needs only its threshold of members, so it misses less often than a single agent, and the median commit arrives at about half the estimate. With quotes at the median instead, a BFT committee misses more often than a single node would (68\% against 50\%). With a mix of fast and slow nodes, the estimate was 240\,s and the median commit 44\,s. The estimate is safe but pessimistic without faults, which motivates a probabilistic deadline check (\S\ref{sec:conc}).

\begin{table}[t]
\caption{Deadline misses with random response times (quotes at the 90th percentile).}
\label{tab:deadline}
\small
\begin{tabular}{@{}lrrr@{}}
\toprule
Mode & Predicted miss & Observed & \makecell[r]{Median commit\\/ estimate} \\
\midrule
\mdirect, 1 member & 0.100 & 0.106 & 0.47 \\
\mcft, 3 members & 0.028 & 0.027 & 0.50 \\
\mbft, 4 members & 0.052 & 0.056 & 0.58 \\
\bottomrule
\end{tabular}
\end{table}

\subsection{Agreement protocols}
\label{sec:eval:protocols}

\paragraph{Matching is not enough.} Suppose each correct member is right with probability 0.9, independently. If a committee can decide only by a quorum of identical outputs, faulty members can stay silent and force every correct member to match. A three-member CFT committee then finds a match in 97.2\% of tasks. A four-member BFT committee with one faulty member finds one in only 72.9\%, and a seven-member committee with two faulty members in 59.0\%. Members beyond $3f+1$ restore the rate (97.4\% with eight members and one faulty member), at a higher price. These rates assume independent errors, and that correct members write identical text whenever they are right. Correlated errors, which are common among independently written programs and models~\cite{knight1986experimental,ron2026nversion}, make it likelier that wrong answers match. With differently worded outputs, matching fails far more often, which is what the protocols of \S\ref{sec:protocols} address.

\paragraph{Rank, then agree, in operation.} We ran the BFT protocol in the simulator on a four-member committee in one region: 2\,ms per message, 500\,ms runs, 200\,ms ranking runs, and a 1{,}000\,ms deadline. In the normal case it sent 47 protocol messages; the members decided at 722\,ms and the client accepted the result at 724\,ms. That matches the normal-case formula of \S\ref{sec:protocols:bft}, and it is later than the 624\,ms that textbook PBFT pricing predicts, because the ranking run and the exchange of outputs are not in that price. With a primary that proposes nothing, the members' timers replaced it and the client accepted at 924\,ms. With a crashed primary, the members waited out the output time limit before ranking, and the task missed its deadline. The worst-case bound for these time limits is 1{,}022\,ms, beyond the deadline. This case illustrates why the planner must budget the worst case: a plan priced and timed for the normal case could not have held its promise. With shorter time limits the same crash was survived. Other scripted faults behaved as intended. A primary that sent two different bundles was exposed by proof at every correct member. A forged prepare blamed its sender and never the primary. An output ranked first only by its faulty author did not win. An author that sent two different outputs was excluded.

\paragraph{Differently worded answers.} A four-member math committee ($f = 1$), whose correct members write each answer in different forms, was run 500 times with response times drawn from the latency model. Counting identical outputs failed in all 500 runs. Under rank, then agree, the committee decided in 494 runs, every decided answer was correct, and 6 runs expired at the deadline.

\paragraph{Adversarial schedules.} We drove the protocol state machines through 150 randomized schedules with $f \in \{1, 2\}$, message delays of up to 300\,ms, losses of up to 10\% of messages in half the schedules, and $f$ faulty members. Each faulty member was given a random behavior: equivocating as primary, staying silent, forging prepares, favoring one output, omitting rankings, withholding prepares, commits, or view changes, or sending its output to some members only. The primary was faulty in at least half the schedules. In no schedule did two correct members decide different bundles or results, and every result a client accepted was one that correct members decided. In 60 further schedules without losses, every correct member decided. This is evidence, not a proof: the protocol is not model-checked.

\paragraph{The median rule.} We enumerated every place from 1 to 4 for every ranking of a bundle of $k$ rankings, up to $f$ of them faulty, to check where a candidate's score can fall when authors rank their own output first (Table~\ref{tab:median}). Both medians always stay within the correct places. Within the places given by correct members \emph{other than the author}, so that an author's self-vote cannot decide alone, only the upper median holds at $k = 2f + 2$. This is why the rule uses the upper median. With $k = 2f+1$ neither holds, which is the lift a faulty primary can perform (\S\ref{sec:protocols:bft}).

\begin{table}[t]
\caption{Is the score within the correct places? Lower/upper median, authors ranking their own output first.}
\label{tab:median}
\small
\begin{tabular}{@{}rrcc@{}}
\toprule
$f$ & $k$ & All correct places & \makecell{Correct places\\other than the author's} \\
\midrule
1 & 3 & yes / yes & no / no \\
1 & 4 & yes / yes & no / yes \\
2 & 5 & yes / yes & no / no \\
2 & 6 & yes / yes & no / yes \\
2 & 7 & yes / yes & yes / yes \\
\bottomrule
\end{tabular}
\end{table}

\paragraph{Propose, amend, rate, analytically.} The CFT protocol is not yet simulated, so we evaluate its cost formulas on a three-member committee in one region: every message 1 credit and 2\,ms, a 500\,ms run at 10 credits, a 1{,}000\,ms deadline, checks and rankings of 200\,ms, and 50\,ms of processing. Textbook Paxos with three runs is priced at 49 credits and estimated at 572\,ms. In the normal case the protocol costs 29 credits, or 49 if a check costs as much as a run, and takes 772\,ms, because the checks follow the run instead of running beside it. With an amendment round it costs 37 credits and takes 976\,ms. Budgeting one change of leader raises the planned cost to 98 credits, or 218 with checks and rankings priced as runs, and the time bound to about 1.9\,s, because a replacement leader may have to run the task again. Under worst-case budgeting, this task would need a deadline near two seconds. Crash tolerance with leader replacement is cheap in credits and expensive in time.

\subsection{Limitations of this evaluation}

Plan quality is measured only on small batches, and nothing bounds how far large bounded plans are from optimal. Locations are synthetic, distance stands in for latency and price, and the node profiles come from published figures, not from measurements of our nodes. Simulated members are idealized: correct members never err, they judge others' outputs perfectly, and the analyses assume independent errors, although real models share failure modes~\cite{knight1986experimental,ron2026nversion,he2026honest}. The protocols' guarantees therefore rest on the arguments of \S\ref{sec:protocols} and on randomized testing, not on model checking. Answer quality with real models is not measured. Section~\ref{sec:conc} outlines that evaluation.
```

### Final state of `sec_eval.tex`

```latex
\section{Evaluation}
\label{sec:eval}

We evaluate four questions. How close are bounded plans to optimal (\S\ref{sec:eval:quality})? How long does planning take as the pool grows (\S\ref{sec:eval:time})? How do derived regions and the conservative latency estimate behave (\S\ref{sec:eval:regions})? And do the agreement protocols decide when correct outputs differ and members lie, and at what cost (\S\ref{sec:eval:protocols})?

\paragraph{Setup.} The planner solves~\eqref{eq:ilp} with SCIP~10. It does not yet price our protocols (\S\ref{sec:protocols:pricing}). In the terms of \S\ref{sec:model:cost}, it prices the normal case of textbook protocols in which every member runs the task: a CFT committee as single-decree Paxos~\cite{lamport2001paxos}, with $\alpha = 5$, $\beta = 0$, $h = 4$, and the leader replying; a BFT committee as PBFT~\cite{castro1999practical}, with $\alpha = 0$, $\beta = 4$, $h = 5$, and every member replying. Plans are executed in a discrete-event simulator in virtual time. Messages travel over the link table's latencies, and a fault script can crash members, delay, drop, or duplicate messages, partition links, or make members lie. An optional seeded latency model draws response times from node profiles. Simulated LLM members produce outputs of known correctness. In the math and code workloads, correct members write the same correct result in different ways, as different models would. A simulated correct ranker places its own output first, then the outputs that are correct, then the rest, so it judges others perfectly but favors itself. Planning instances are generated. Small batches have six agents and one to three tasks, with hand-made regions or regions derived from locations. Large batches for timing have 100 to 5{,}000 agents, either on 6 to 12 generated regions or, for derived regions, at twelve sites of uneven size plus 2\% isolated agents. Each large case was timed once on a shared machine.

\subsection{Plan quality}
\label{sec:eval:quality}

Table~\ref{tab:quality} compares the bounded search with the exact optimum, obtained by enumeration, on small batches. The per-task search (Algorithm~\ref{alg:single}) found each task's cheapest committee in every one of 1{,}871 cases, and an earlier check against brute force agreed on all 689 single-task cases. No invalid plan was returned, and \textsc{Infeasible} was never reported for a feasible batch. Between 90\% and 96\% of the bounded plans were optimal, and the mean cost was 0.5--1.1\% above the optimum. Fewer regions leave fewer alternatives: with one region about 85\% of plans were optimal. Both parts of the pool are needed. Without the greedy committees, 13 of the 178 feasible batches got no plan. With only the greedy committees, 12 fewer plans were optimal.

\begin{table}[t]
\caption{Bounded search against the exact optimum on small batches.}
\label{tab:quality}
\footnotesize
\begin{tabular}{@{}lrrrr@{}}
\toprule
Regions & \makecell[r]{Cheapest\\committee} & \makecell[r]{Feasible\\planned} & \makecell[r]{Plans\\optimal} & \makecell[r]{Cost / opt.\\mean, worst} \\
\midrule
hand-made, 3 & 618/618 & 177/178 & 94\% & 1.005, 1.21 \\
derived, 150\,km & 632/632 & 183/183 & 96\% & 1.007, 1.63 \\
derived, 1{,}500\,km & 621/621 & 181/181 & 90\% & 1.011, 1.63 \\
\bottomrule
\end{tabular}
\end{table}

Routing pairwise messages through the primary (\S\ref{sec:model:cost}) costs little in plan quality. On 258 feasible small batches with CFT and BFT tasks, plans chosen by planned cost had exact costs 0.1\% above the smallest possible exact cost on average and 7.5\% above at worst. The planned cost overstated the exact cost of the same plan by 1.5\% on average and 20\% at worst, and by 12--21\% over whole plans at scale. That overstatement is the price of a budget check that is always safe.

\subsection{Planning time}
\label{sec:eval:time}

Table~\ref{tab:time} gives the bounded search's time, including the solver and the validator, on batches with $10^{10}$ to $10^{24}$ possible committees. With few regions, building the pools takes under a second, and most of the time goes to checks that touch every quote, such as eligibility. Time grows roughly linearly with the number of quotes (tasks times agents). Beyond that, the number of regions drives the time. With many regions the deadline caps dominate: in the 34-region case they took 83\% of generation time, with 2{,}260 runs of the deadline step at 23 caps each on average. The two prunings of \S\ref{sec:planning:single} cut a greedy plan for 10{,}000 agents and 200 tasks under binding deadlines from 45.5\,s to 1.5\,s, with identical single-task optima. Binding deadlines now cost about twice the loose-deadline time, against about 70 times before. Choosing the lexicographically first optimum adds 0.1--0.4\,s, and assigning regions at most 0.3\,s, at 1{,}000 to 5{,}000 agents.

\begin{table}[t]
\caption{Bounded planning time. ``Binding'': deadlines that exclude the cheapest committees.}
\label{tab:time}
\small
\begin{tabular}{@{}lrrr@{}}
\toprule
Agents, tasks, $f$ & Regions & Loose & Binding \\
\midrule
100, 10, 2 & 6 & 0.1\,s & -- \\
1{,}000, 50, 3 & 8 & 1.4\,s & 1.9\,s \\
2{,}000, 100, 2 & 10 & 4.6\,s & -- \\
5{,}000, 100, 2 & 12 & 9.0\,s & 11.3\,s \\
1{,}000, 50, 3 & 34 (26 single-agent) & 3.8\,s & 10.1\,s \\
5{,}000, 100, 2 & 35 (3{,}000\,km limit) & 18.1\,s & 30.3\,s \\
5{,}000, 100, 2 & 119 (105 single-agent) & 115\,s & $>$5\,min \\
\bottomrule
\end{tabular}
\end{table}

The integer program over the pool is usually quick, but not always. On 17 batches of 1{,}000 to 5{,}000 agents, with pools of about 600 to 1{,}800 committees, SCIP solved 15 in 0.2 to 24.6\,s, most within a few seconds. Two reached its 30\,s limit. Their plans were then not accepted, because a bounded plan that is not proven best over its pool is reported as unresolved, although they were within 0.05\% and 0.19\% of the pool's lower bound.

\subsection{Regions and latency estimates}
\label{sec:eval:regions}

\begin{table}[t]
\caption{Regions derived by clustering (12 sites plus 2\% isolated agents).}
\label{tab:regions}
\small
\begin{tabular}{@{}rrlrr@{}}
\toprule
Agents & Limit & \makecell[l]{Regions\\(single-agent)} & \makecell[r]{Largest latency\\overstatement} & Time \\
\midrule
1{,}000 & 50\,km & 50 (22) & 1\,ms & 1.1\,s \\
1{,}000 & 150\,km & 33 (21) & 2\,ms & 0.9\,s \\
1{,}000 & 500\,km & 28 (15) & 7\,ms & 0.8\,s \\
5{,}000 & 150\,km & 103 (83) & 2\,ms & 11.3\,s \\
5{,}000 & 500\,km & 63 (26) & 9\,ms & 9.6\,s \\
\bottomrule
\end{tabular}
\end{table}

\paragraph{Derived regions.} Table~\ref{tab:regions} shows the regions derived from agent locations. At 150\,km the twelve sites were recovered exactly. Every other region holds one or two isolated agents, and these single-agent regions inflate the region count and, with it, the planning time of Table~\ref{tab:time}. On the example scenarios, derived regions changed no plan's status and no committee, and costs were equal or 3 credits higher.

\paragraph{Deadlines under random response times.} The latency estimate (\S\ref{sec:model:cost}) assumes the slowest member. Table~\ref{tab:deadline} executes plans 2{,}000 times each with response times drawn from node profiles, quotes taken at each node's 90th percentile, and agreement simulated by counting identical results. The observed miss rates match the order-statistic predictions. A committee needs only its threshold of members, so it misses less often than a single agent, and the median commit arrives at about half the estimate. With quotes at the median instead, a BFT committee misses more often than a single node would (68\% against 50\%). With a mix of fast and slow nodes, the estimate was 240\,s and the median commit 44\,s. The estimate is safe but pessimistic without faults, which motivates a probabilistic deadline check (\S\ref{sec:conc}).

\begin{table}[t]
\caption{Deadline misses with random response times (quotes at the 90th percentile).}
\label{tab:deadline}
\small
\begin{tabular}{@{}lrrr@{}}
\toprule
Mode & Predicted miss & Observed & \makecell[r]{Median commit\\/ estimate} \\
\midrule
\mdirect, 1 member & 0.100 & 0.106 & 0.47 \\
\mcft, 3 members & 0.028 & 0.027 & 0.50 \\
\mbft, 4 members & 0.052 & 0.056 & 0.58 \\
\bottomrule
\end{tabular}
\end{table}

\subsection{Agreement protocols}
\label{sec:eval:protocols}

\paragraph{Matching is not enough.} Suppose each correct member is right with probability 0.9, independently. If a committee can decide only by a quorum of identical outputs, faulty members can stay silent and force every correct member to match. A three-member CFT committee then finds a match in 97.2\% of tasks. A four-member BFT committee with one faulty member finds one in only 72.9\%, and a seven-member committee with two faulty members in 59.0\%. Members beyond $3f+1$ restore the rate (97.4\% with eight members and one faulty member), at a higher price. These rates assume independent errors, and that correct members write identical text whenever they are right. Correlated errors, which are common among independently written programs and models~\cite{knight1986experimental,ron2026nversion}, make it likelier that wrong answers match. With differently worded outputs, matching fails far more often, which is what the protocols of \S\ref{sec:protocols} address.

\paragraph{Rank, then agree, in operation.} We ran the BFT protocol in the simulator on a four-member committee in one region: 2\,ms per message, 500\,ms runs, 200\,ms ranking runs, and a 1{,}000\,ms deadline. In the normal case it sent 47 protocol messages; the members decided at 722\,ms and the client accepted the result at 724\,ms. That matches the normal-case formula of \S\ref{sec:protocols:bft}, and it is later than the 624\,ms that textbook PBFT pricing predicts, because the ranking run and the exchange of outputs are not in that price. With a primary that proposes nothing, the members' timers replaced it and the client accepted at 924\,ms. With a crashed primary, the members waited out the output time limit before ranking, and the task missed its deadline. The worst-case bound for these time limits is 1{,}022\,ms, beyond the deadline. This case illustrates why the planner must budget the worst case: a plan priced and timed for the normal case could not have held its promise. With shorter time limits the same crash was survived. Other scripted faults behaved as intended. A primary that sent two different bundles was exposed by proof at every correct member. A forged prepare blamed its sender and never the primary. An output ranked first only by its faulty author did not win. An author that sent two different outputs was excluded.

\paragraph{Differently worded answers.} A four-member math committee ($f = 1$), whose correct members write each answer in different forms, was run 500 times with response times drawn from the latency model. Counting identical outputs failed in all 500 runs. Under rank, then agree, the committee decided in 494 runs, every decided answer was correct, and 6 runs expired at the deadline.

\paragraph{Adversarial schedules.} We drove the protocol state machines through 150 randomized schedules with $f \in \{1, 2\}$, message delays of up to 300\,ms, losses of up to 10\% of messages in half the schedules, and $f$ faulty members. Each faulty member was given a random behavior: equivocating as primary, staying silent, forging prepares, favoring one output, omitting rankings, withholding prepares, commits, or view changes, or sending its output to some members only. The primary was faulty in at least half the schedules. In no schedule did two correct members decide different bundles or results, and every result a client accepted was one that correct members decided. In 60 further schedules without losses, every correct member decided. This is evidence, not a proof: the protocol is not model-checked.

\paragraph{The median rule.} We enumerated every place from 1 to 4 for every ranking of a bundle of $k$ rankings, up to $f$ of them faulty, to check where a candidate's score can fall when authors rank their own output first (Table~\ref{tab:median}). Both medians always stay within the correct places. Within the places given by correct members \emph{other than the author}, so that an author's self-vote cannot decide alone, only the upper median holds at $k = 2f + 2$. This is why the rule uses the upper median. With $k = 2f+1$ neither holds, which is the lift a faulty primary can perform (\S\ref{sec:protocols:bft}).

\begin{table}[t]
\caption{Is the score within the correct places? Lower/upper median, authors ranking their own output first.}
\label{tab:median}
\small
\begin{tabular}{@{}rrcc@{}}
\toprule
$f$ & $k$ & All correct places & \makecell{Correct places\\other than the author's} \\
\midrule
1 & 3 & yes / yes & no / no \\
1 & 4 & yes / yes & no / yes \\
2 & 5 & yes / yes & no / no \\
2 & 6 & yes / yes & no / yes \\
2 & 7 & yes / yes & yes / yes \\
\bottomrule
\end{tabular}
\end{table}

\paragraph{Propose, amend, rate, analytically.} The CFT protocol is not yet simulated, so we evaluate its cost formulas on a three-member committee in one region: every message 1 credit and 2\,ms, a 500\,ms run at 10 credits, a 1{,}000\,ms deadline, checks and rankings of 200\,ms, and 50\,ms of processing. Textbook Paxos with three runs is priced at 49 credits and estimated at 572\,ms. In the normal case the protocol costs 29 credits, or 49 if a check costs as much as a run, and takes 772\,ms, because the checks follow the run instead of running beside it. With an amendment round it costs 37 credits and takes 976\,ms. Budgeting one change of leader raises the planned cost to 98 credits, or 218 with checks and rankings priced as runs, and the time bound to about 1.9\,s, because a replacement leader may have to run the task again. Under worst-case budgeting, this task would need a deadline near two seconds. Crash tolerance with leader replacement is cheap in credits and expensive in time.

\subsection{Limitations of this evaluation}

Plan quality is measured only on small batches, and nothing bounds how far large bounded plans are from optimal. Locations are synthetic, distance stands in for latency and price, and the node profiles come from published figures, not from measurements of our nodes. Simulated members are idealized: correct members never err, they judge others' outputs perfectly, and the analyses assume independent errors, although real models share failure modes~\cite{knight1986experimental,ron2026nversion,he2026honest}. The protocols' guarantees therefore rest on the arguments of \S\ref{sec:protocols} and on randomized testing, not on model checking. Answer quality with real models is not measured. Section~\ref{sec:conc} outlines that evaluation.
```

---

## `sec_related.tex` (new)

New. Related work from the literature search R2 (DECISIONS DEC-76): scheduling and cost-aware model selection; fault-tolerant allocation, team formation, and placement; consensus, replication, and accountability; agreement on differing values; combining LLM outputs; agreement among LLM agents.

### `sec_related.tex`, change 1 of 1

The whole file is new (lines 1–16). Its text is the final state below.

### Final state of `sec_related.tex`

```latex
\section{Related Work}
\label{sec:related}

We searched OpenAlex systematically for six questions: cost-aware selection of LLMs; fault-tolerant task allocation and the placement of quorums and leaders; agreement among LLM agents; agreement on values that differ; accountability in Byzantine protocols; and choosing among several LLM outputs. The 17 queries returned 1{,}503 distinct records. We screened their titles, read the abstracts of the closest works, and added landmark works that the queries missed. We keep the log of every screened record.

\paragraph{Scheduling and cost-aware model selection.} Cluster schedulers place work on heterogeneous machines under capacity limits~\cite{verma2015borg}, learned schedulers optimize such placements from experience~\cite{mao2019learning}, and offloading in mobile edge computing trades latency against energy and cost~\cite{mao2017survey}. Assignment under capacities is the generalized assignment problem and its relatives~\cite{oncan2007survey}. For LLMs, routers and cascades choose which model answers a query, trading quality against price~\cite{chen2023frugalgpt,ong2025routellm,dekoninck2024unified}. Batch-level routing assigns a batch of queries to models under cost and capacity limits~\cite{markovic2026robust}, which is the closest planning formulation to ours. ThriftLLM selects an ensemble of LLMs under a cost budget for classification queries~\cite{huang2025thriftllm}. These methods serve a query with one model, or combine several models' answers to improve quality. None of them sizes a group for fault tolerance, reconciles the group's outputs by a protocol, or prices the protocol's messages by location.

\paragraph{Fault-tolerant allocation, team formation, and placement.} Multi-robot task allocation~\cite{gerkey2004formal}, coalition formation~\cite{shehory1998methods}, and team formation~\cite{lappas2009finding} assemble groups whose combined skills cover a task. Several lines of work add robustness to members that fail. Fault-tolerant mechanism design studies how to allocate tasks to self-interested agents that may fail to complete them~\cite{porter2008fault}. Robust team formation seeks teams that remain effective when members drop out~\cite{crawford2016evaluating,schwind2023algorithms}, and redundant assignment gives tasks extra agents to absorb uncertain performance~\cite{malencia2021fair}. In our model, skills are never pooled: every member must be able to do the whole task, because the purpose of the group is redundancy plus agreement, and members may lie, not only fail. Placement of replicated services is studied too. Quorum placement puts the members of a quorum system on network nodes, under node capacities, to minimize client access delay~\cite{gupta2005quorum}. Geo-replicated BFT systems choose their leader by measured latency~\cite{eischer2018latency} or form compact quorums to cut wide-area latency~\cite{berger2023chasing}. These systems place one replicated service. We choose, per task and across a batch, the protocol, the committee, and the leader at planning time, priced by the protocol's messages. He and Yu~\cite{he2026honest} formulate the choice of a committee of LLM validators as a Pareto problem over latency, cost, capability, and calibrated failure budgets, and enumerate committees for one workload domain. Our planner instead solves the batch problem exactly over the candidates it builds, finds each task's cheapest committee in polynomial time, and derives prices from protocol messages.

\paragraph{Consensus, replication, and accountability.} Paxos~\cite{lamport1998part,lamport2001paxos}, Viewstamped Replication~\cite{oki1988viewstamped,liskov2012viewstamped}, and Raft~\cite{ongaro2014search} tolerate $f$ crashes with $2f+1$ replicas; PBFT~\cite{castro1999practical,castro2002practical} and HotStuff~\cite{yin2019hotstuff} tolerate $f$ Byzantine replicas with $3f+1$~\cite{lamport1982byzantine,pease1980reaching}. Consensus is impossible in a fully asynchronous system with even one crash~\cite{fischer1985impossibility}, so these protocols are safe under any timing and live under partial synchrony~\cite{dwork1988consensus}. Fast Byzantine consensus decides in two message delays with more replicas~\cite{martin2006fast,kuznetsov2021revisiting}. All of them replicate a deterministic state machine~\cite{schneider1990implementing}. Our protocols keep their safety arguments: majority intersection, storing before release, and PBFT's prepare and commit. They change what is agreed on, a stored answer or a bundle of rankings, and add a rule that turns the agreed rankings into a result. Our proofs against an equivocating primary follow the idea of Byzantine fault detection~\cite{haeberlen2006case}. Accountable consensus goes further: Polygraph identifies the members that caused disagreement when more than a third are faulty~\cite{civit2021polygraph}, and BFT forensics characterizes which culprits PBFT, HotStuff, and Algorand can identify after a safety violation~\cite{sheng2021bft}. Our protocol gives proofs only within the fault bound.

\paragraph{Agreement on differing values.} Classical consensus agrees on a proposed value. Several variants instead constrain how the decision relates to correct members' inputs, as our median rule does. Approximate agreement decides real values within the range of the correct inputs~\cite{dolev1986reaching}. Median validity requires the decision to be close to the median of the correct inputs~\cite{stolz2016byzantine}. Civit et al. characterize which validity properties consensus can achieve, and at what cost~\cite{civit2023validity}. Byzantine preferential voting agrees on rankings of candidates, with a Pareto validity condition and the Kemeny median~\cite{melnyk2018byzantine}. Our bounded-influence property is a validity condition of this kind, stated on a candidate's places rather than on input values. We obtain it by agreeing first on a bundle of rankings and then applying a fixed rule. Byzantine-robust aggregation in distributed learning uses medians and similar rules for the same reason, to bound the influence of $f$ arbitrary inputs~\cite{blanchard2017machine,yin2018byzantine}. Software fault tolerance met the problem of outputs that differ long ago. N-version programming votes among independently written versions~\cite{avizienis1985n}, and generalized voters, such as a median voter over a metric space, handle outputs that are close but not equal~\cite{lorczak1989theoretical}. The same line of work showed that independently written versions fail together far more often than independence predicts~\cite{knight1986experimental}. A recent replication finds the same with AI coding agents~\cite{ron2026nversion}, and He and Yu argue that LLM validators built on related models can endorse the same wrong answer while following the protocol~\cite{he2026honest}. Such common-mode failures do not break agreement, but they limit what agreement says about correctness, which is why we claim agreement and not correct answers.

\paragraph{Combining LLM outputs.} Multi-agent frameworks~\cite{wu2023autogen,li2023camel,hong2024metagpt} and debate~\cite{du2024improving} improve reasoning by letting agents exchange and critique answers. Analyses find that debate's gains depend strongly on configuration~\cite{smit2024should}, and that voting helps reasoning tasks while more discussion rounds can reduce accuracy~\cite{kaesberg2025voting}. Self-consistency takes the most frequent of several sampled answers~\cite{wang2023selfconsistency}, which presumes answers that can be compared. Universal self-consistency asks a model to pick the most consistent of several free-form answers~\cite{chen2023universal}. LLM-Blender ranks candidate outputs pairwise and fuses the best~\cite{jiang2023llmblender}, and Mixture-of-Agents has layers of models aggregate each other's outputs~\cite{wang2025mixture}. Aggregating samples of one strong model can beat mixing different models~\cite{li2025rethinking}, a caution for committees that mix models. LLM-PeerReview has several models score each candidate and selects the best~\cite{chen2025scoring}, close to our ranking step but without faulty members. LLM judges are useful but biased, including toward their own generations~\cite{zheng2023judging,panickssery2024llm}. This is one reason our rule takes a median, which bounds the weight of any single ranking. None of these methods guarantees that members reach the same choice when some of them, or the aggregator, are faulty.

\paragraph{Agreement among LLM agents.} Several recent systems borrow from Byzantine fault tolerance. WBFT weights the votes of LLM nodes in a leader-based protocol without a change of leader~\cite{luo2025weighted}. CP-WBFT weights votes by the models' reported confidence~\cite{zheng2026rethinking}. DecentLLMs has evaluator agents score proposals and aggregates the scores by a geometric median, relying on broadcast for agreement~\cite{jo2025byzantine}. Another approach filters incoming messages at each receiver under local fault assumptions~\cite{lee2026robust}. BlockAgents coordinates agents through a blockchain with stake-based roles~\cite{chen2024blockagents}. The Six Sigma Agent uses consensus over decomposed steps to raise reliability~\cite{patel2026sixsigma}, and Agora allocates reasoning steps by auction~\cite{zhou2026agora}. The closest design for crash faults is Aegean~\cite{ruan2025reaching}: a leader-based protocol with Raft-like terms and leader changes, in which agents refine a shared set of answers until enough of them are equivalent for several rounds. Other studies measure the problem itself. Faulty agents degrade multi-agent collaboration depending on its structure~\cite{huang2025resilience}. LLM agents prompted to play a Byzantine consensus game often fail to agree, mostly through lost liveness~\cite{berdoz2026can}. Classical resilient-consensus filters placed around LLM agents improve agreement~\cite{anand2026resilient}. Compared with these systems, our protocols aim for the classical guarantees. Agreement holds under any timing despite a faulty leader or primary; termination holds under partial synchrony; and, for BFT, a primary that equivocates leaves signed proof. The protocol logic runs as code, and only outputs, checks, and rankings come from models. The protocols are designed together with a planner that sizes, places, and prices the committee for each task's budget and deadline, including the protocol's worst case.
```

---

## `sec_conc.tex` (modified)

The conclusion was an empty heading. It now discusses streams of tasks, measured proficiency and reliability, replacing worst-case budgets, evaluation with real models (the benchmarks from the original evaluation section), and a deployed system, then concludes.

### `sec_conc.tex`, change 1 of 2

Original line 1 → final line 1.

**Original**

```latex
\section{Conclusion}
```

**Final**

```latex
\section{Discussion, Future Work, and Conclusion}
```

### `sec_conc.tex`, change 2 of 2

Final lines 3–20 added, after original line 2.

**Final**

```latex

\paragraph{From batches to streams.} The planner solves one batch at a known planning time. A deployment receives tasks continuously. The natural extension plans short batches in a rolling window. Agents still serving earlier tasks contribute fewer free slots, and an admission rule rejects or defers tasks that no committee can serve within budget and deadline. Because each task's cheapest committees are computed exactly and independently (\S\ref{sec:planning:single}), some of this work could be reused across windows. Online matching with competitive guarantees is a further step.

\paragraph{Measured proficiency and reliability.} The current model excludes skill proficiency and reliability estimates on purpose. Every eligible agent is treated as able, and the fault bound $f$ is an assumption, not an estimate. Measured proficiency per task type would let the most proficient member lead the CFT protocol and weight its rankings. It must be measured, not self-reported, since a member can simply report full confidence~\cite{lee2026robust}. Proficiency must not reduce the number of members a Byzantine quorum counts. Reliability estimates learned from outcomes, for instance with Bayesian updates, could flag agents whose behavior drifts. Correlated failures also matter: independently built versions fail together more often than independence predicts~\cite{knight1986experimental,ron2026nversion}, so members operated by one party, or built on one model family, should count as one failure domain, and the bound $f$ should be estimated with that in mind~\cite{he2026honest}.

\paragraph{Replacing worst-case budgets.} Worst-case budgeting keeps the plan's promises unconditional, but it is expensive: a CFT task with one possible change of leader is budgeted more than twice the time of its normal case (\S\ref{sec:eval:protocols}). Profiling how often protocols reach their worst case would let the planner budget a quantile instead. The latency estimate's own pessimism, with median commits at half the estimate, suggests a probabilistic deadline check alongside the worst case.

\paragraph{Evaluation with real models.} The next evaluation replaces simulated members with LLM agents on three kinds of benchmark:
\begin{itemize}
  \item tasks with ground-truth answers, scored by exact match and F1: SQuAD~\cite{rajpurkar2016squad}, TriviaQA~\cite{joshi2017triviaqa}, Natural Questions~\cite{kwiatkowski2019natural}, GSM8K~\cite{cobbe2021training}, MATH~\cite{hendrycks2measuring}, HotpotQA~\cite{yang2018hotpotqa}, and LogiQA~\cite{liu2021logiqa};
  \item efficiency-oriented code benchmarks, which distinguish correct solutions by runtime and memory: BigO(Bench)~\cite{chambon2025bigo}, EvalPerf~\cite{liu2024evaluating}, EffiBench~\cite{huang2024effibench}, Mercury~\cite{du2024mercury}, COFFE~\cite{peng2025coffe}, and PIE~\cite{shypulalearning};
  \item open-ended tasks with many valid outputs, judged on faithfulness, coherence, relevance, and conciseness: MT-Bench~\cite{bai2024mt}, Chatbot Arena~\cite{chiang2024chatbot}, UserSumBench~\cite{wang2024usersumbench}, SynthSimpliEval~\cite{liu2025evaluation}, SODA~\cite{mendoncca2024soda}, and ToQB~\cite{yim2024task}.
\end{itemize}
The open-ended tasks are where agreement on one of several different outputs matters most, and where the rankings themselves must be studied: how often correct members agree on a best output, how far persuasive text sways them, and how the agreement protocols compare in quality with debate and with self-consistency. The same evaluation would measure the price and time of checks and rankings, which the protocols' costs need, and the probabilities that the matching analysis of \S\ref{sec:eval:protocols} assumes.

\paragraph{Toward a deployed system.} Beyond simulation, the framework needs durable reservations and recovery for the orchestrator, agents that run as separate processes, and the protocols over authenticated channels. Regions should be derived from measured latencies, not distances, and kept stable as agents join and leave.

\paragraph{Conclusion.} We presented a framework that treats fault tolerance as a per-task scheduling decision for pools of LLM agents. Each task is served by a single agent, a crash-tolerant committee, or a Byzantine-tolerant committee, priced by its members' compute and by its protocol's messages over a region table. The batch problem is strongly NP-hard, but committee costs separate per member once the leader is fixed. This yields an exact search for each task's cheapest committee, a bounded pool that an integer program resolves into plans (optimal in 90 to 96\% of our small test batches, and 0.5 to 1.1\% above the optimum on average), and a deterministic choice among optima, with every plan independently validated. Because correct LLM agents rarely produce identical outputs, we gave two agreement protocols that decide among different outputs while keeping the classical guarantees. Propose, amend, rate never delivers two different answers, even across changes of leader. Rank, then agree uses PBFT to decide a bundle of signed rankings, bounds faulty members' influence by the upper median, and exposes an equivocating primary by proof. In simulation the planner scales to thousands of agents, and the Byzantine protocol decided in a case where counting identical outputs never did.
```

### Final state of `sec_conc.tex`

```latex
\section{Discussion, Future Work, and Conclusion}
\label{sec:conc}

\paragraph{From batches to streams.} The planner solves one batch at a known planning time. A deployment receives tasks continuously. The natural extension plans short batches in a rolling window. Agents still serving earlier tasks contribute fewer free slots, and an admission rule rejects or defers tasks that no committee can serve within budget and deadline. Because each task's cheapest committees are computed exactly and independently (\S\ref{sec:planning:single}), some of this work could be reused across windows. Online matching with competitive guarantees is a further step.

\paragraph{Measured proficiency and reliability.} The current model excludes skill proficiency and reliability estimates on purpose. Every eligible agent is treated as able, and the fault bound $f$ is an assumption, not an estimate. Measured proficiency per task type would let the most proficient member lead the CFT protocol and weight its rankings. It must be measured, not self-reported, since a member can simply report full confidence~\cite{lee2026robust}. Proficiency must not reduce the number of members a Byzantine quorum counts. Reliability estimates learned from outcomes, for instance with Bayesian updates, could flag agents whose behavior drifts. Correlated failures also matter: independently built versions fail together more often than independence predicts~\cite{knight1986experimental,ron2026nversion}, so members operated by one party, or built on one model family, should count as one failure domain, and the bound $f$ should be estimated with that in mind~\cite{he2026honest}.

\paragraph{Replacing worst-case budgets.} Worst-case budgeting keeps the plan's promises unconditional, but it is expensive: a CFT task with one possible change of leader is budgeted more than twice the time of its normal case (\S\ref{sec:eval:protocols}). Profiling how often protocols reach their worst case would let the planner budget a quantile instead. The latency estimate's own pessimism, with median commits at half the estimate, suggests a probabilistic deadline check alongside the worst case.

\paragraph{Evaluation with real models.} The next evaluation replaces simulated members with LLM agents on three kinds of benchmark:
\begin{itemize}
  \item tasks with ground-truth answers, scored by exact match and F1: SQuAD~\cite{rajpurkar2016squad}, TriviaQA~\cite{joshi2017triviaqa}, Natural Questions~\cite{kwiatkowski2019natural}, GSM8K~\cite{cobbe2021training}, MATH~\cite{hendrycks2measuring}, HotpotQA~\cite{yang2018hotpotqa}, and LogiQA~\cite{liu2021logiqa};
  \item efficiency-oriented code benchmarks, which distinguish correct solutions by runtime and memory: BigO(Bench)~\cite{chambon2025bigo}, EvalPerf~\cite{liu2024evaluating}, EffiBench~\cite{huang2024effibench}, Mercury~\cite{du2024mercury}, COFFE~\cite{peng2025coffe}, and PIE~\cite{shypulalearning};
  \item open-ended tasks with many valid outputs, judged on faithfulness, coherence, relevance, and conciseness: MT-Bench~\cite{bai2024mt}, Chatbot Arena~\cite{chiang2024chatbot}, UserSumBench~\cite{wang2024usersumbench}, SynthSimpliEval~\cite{liu2025evaluation}, SODA~\cite{mendoncca2024soda}, and ToQB~\cite{yim2024task}.
\end{itemize}
The open-ended tasks are where agreement on one of several different outputs matters most, and where the rankings themselves must be studied: how often correct members agree on a best output, how far persuasive text sways them, and how the agreement protocols compare in quality with debate and with self-consistency. The same evaluation would measure the price and time of checks and rankings, which the protocols' costs need, and the probabilities that the matching analysis of \S\ref{sec:eval:protocols} assumes.

\paragraph{Toward a deployed system.} Beyond simulation, the framework needs durable reservations and recovery for the orchestrator, agents that run as separate processes, and the protocols over authenticated channels. Regions should be derived from measured latencies, not distances, and kept stable as agents join and leave.

\paragraph{Conclusion.} We presented a framework that treats fault tolerance as a per-task scheduling decision for pools of LLM agents. Each task is served by a single agent, a crash-tolerant committee, or a Byzantine-tolerant committee, priced by its members' compute and by its protocol's messages over a region table. The batch problem is strongly NP-hard, but committee costs separate per member once the leader is fixed. This yields an exact search for each task's cheapest committee, a bounded pool that an integer program resolves into plans (optimal in 90 to 96\% of our small test batches, and 0.5 to 1.1\% above the optimum on average), and a deterministic choice among optima, with every plan independently validated. Because correct LLM agents rarely produce identical outputs, we gave two agreement protocols that decide among different outputs while keeping the classical guarantees. Propose, amend, rate never delivers two different answers, even across changes of leader. Rank, then agree uses PBFT to decide a bundle of signed rankings, bounds faulty members' influence by the upper median, and exposes an equivocating primary by proof. In simulation the planner scales to thousands of agents, and the Byzantine protocol decided in a case where counting identical outputs never did.
```

---

## `_framework.bib` (new)

New. Every work the paper cites that its first version did not, 60 entries (DECISIONS DEC-79): first the 40 written for the rewrite, then the 20 moved unchanged from `_system.bib` (13) and `_learning.bib` (7). The paper takes all its new citations from this file.

### `_framework.bib`, change 1 of 1

The whole file is new (lines 1–514). Its text is the final state below.

### Final state of `_framework.bib`

```bibtex
% Every work the paper cites that its first version did not (DECISIONS DEC-79).
% First the entries written for the rewrite (DEC-75, DEC-76), then the entries moved
% unchanged from _system.bib and _learning.bib. Add new citations here.

@article{achterberg2009scip,
  author  = {Achterberg, Tobias},
  title   = {{SCIP}: Solving Constraint Integer Programs},
  journal = {Mathematical Programming Computation},
  volume  = {1},
  number  = {1},
  pages   = {1--41},
  year    = {2009}
}

@book{garey1979computers,
  author    = {Garey, Michael R. and Johnson, David S.},
  title     = {Computers and Intractability: A Guide to the Theory of {NP}-Completeness},
  publisher = {W. H. Freeman},
  address   = {New York},
  year      = {1979}
}

@article{murtagh1983survey,
  author  = {Murtagh, Fionn},
  title   = {A Survey of Recent Advances in Hierarchical Clustering Algorithms},
  journal = {The Computer Journal},
  volume  = {26},
  number  = {4},
  pages   = {354--359},
  year    = {1983}
}

@article{karney2013algorithms,
  author  = {Karney, Charles F. F.},
  title   = {Algorithms for Geodesics},
  journal = {Journal of Geodesy},
  volume  = {87},
  number  = {1},
  pages   = {43--55},
  year    = {2013}
}

@inproceedings{ester1996density,
  author    = {Ester, Martin and Kriegel, Hans-Peter and Sander, J{\"o}rg and Xu, Xiaowei},
  title     = {A Density-Based Algorithm for Discovering Clusters in Large Spatial Databases with Noise},
  booktitle = {Proceedings of the Second International Conference on Knowledge Discovery and Data Mining (KDD)},
  pages     = {226--231},
  publisher = {AAAI Press},
  year      = {1996}
}

@inproceedings{wang2023selfconsistency,
  author    = {Wang, Xuezhi and Wei, Jason and Schuurmans, Dale and Le, Quoc and Chi, Ed and Narang, Sharan and Chowdhery, Aakanksha and Zhou, Denny},
  title     = {Self-Consistency Improves Chain of Thought Reasoning in Language Models},
  booktitle = {International Conference on Learning Representations (ICLR)},
  year      = {2023}
}

@inproceedings{zheng2023judging,
  author    = {Zheng, Lianmin and Chiang, Wei-Lin and Sheng, Ying and Zhuang, Siyuan and Wu, Zhanghao and Zhuang, Yonghao and Lin, Zi and Li, Zhuohan and Li, Dacheng and Xing, Eric P. and Zhang, Hao and Gonzalez, Joseph E. and Stoica, Ion},
  title     = {Judging {LLM}-as-a-Judge with {MT-Bench} and {Chatbot Arena}},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS), Datasets and Benchmarks Track},
  year      = {2023}
}

@inproceedings{panickssery2024llm,
  author    = {Panickssery, Arjun and Bowman, Samuel R. and Feng, Shi},
  title     = {{LLM} Evaluators Recognize and Favor Their Own Generations},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS)},
  year      = {2024}
}

@inproceedings{kaesberg2025voting,
  author    = {Kaesberg, Lars Benedikt and Becker, Jonas and Wahle, Jan Philip and Ruas, Terry and Gipp, Bela},
  title     = {Voting or Consensus? {D}ecision-Making in Multi-Agent Debate},
  booktitle = {Findings of the Association for Computational Linguistics: ACL 2025},
  year      = {2025}
}

@misc{ruan2025reaching,
  author       = {Ruan, Chaoyi and Wang, Yiliang and Shi, Ziji and Li, Jialin},
  title        = {Reaching Agreement Among Reasoning {LLM} Agents},
  year         = {2025},
  howpublished = {arXiv:2512.20184}
}

@misc{chen2023frugalgpt,
  author       = {Chen, Lingjiao and Zaharia, Matei and Zou, James},
  title        = {{FrugalGPT}: How to Use Large Language Models While Reducing Cost and Improving Performance},
  year         = {2023},
  howpublished = {arXiv:2305.05176}
}

@inproceedings{ong2025routellm,
  author    = {Ong, Isaac and Almahairi, Amjad and Wu, Vincent and Chiang, Wei-Lin and Wu, Tianhao and Gonzalez, Joseph E. and Kadous, M. Waleed and Stoica, Ion},
  title     = {{RouteLLM}: Learning to Route {LLMs} from Preference Data},
  booktitle = {International Conference on Learning Representations (ICLR)},
  year      = {2025}
}

@misc{dekoninck2024unified,
  author       = {Dekoninck, Jasper and Baader, Maximilian and Vechev, Martin},
  title        = {A Unified Approach to Routing and Cascading for {LLMs}},
  year         = {2024},
  howpublished = {arXiv:2410.10347}
}

@misc{markovic2026robust,
  author       = {Markovic-Voronov, Jelena and Behdin, Kayhan and Xu, Yuanda and Zhou, Zhengze and Wang, Zhipeng and Mazumder, Rahul},
  title        = {Robust Batch-Level Query Routing for Large Language Models under Cost and Capacity Constraints},
  year         = {2026},
  howpublished = {arXiv:2603.26796}
}

@article{huang2025thriftllm,
  author  = {Huang, Keke and Shi, Yimin and Ding, Dujian and Li, Yifei and Yang, Fei and Lakshmanan, Laks V. S. and Xiao, Xiaokui},
  title   = {{ThriftLLM}: On Cost-Effective Selection of Large Language Models for Classification Queries},
  journal = {Proceedings of the VLDB Endowment},
  volume  = {18},
  number  = {11},
  pages   = {4410--4423},
  year    = {2025}
}

@article{porter2008fault,
  author  = {Porter, Ryan and Ronen, Amir and Shoham, Yoav and Tennenholtz, Moshe},
  title   = {Fault Tolerant Mechanism Design},
  journal = {Artificial Intelligence},
  volume  = {172},
  number  = {15},
  pages   = {1783--1799},
  year    = {2008}
}

@incollection{crawford2016evaluating,
  author    = {Crawford, Chad and Rahaman, Zenefa and Sen, Sandip},
  title     = {Evaluating the Efficiency of Robust Team Formation Algorithms},
  booktitle = {Autonomous Agents and Multiagent Systems},
  series    = {Lecture Notes in Computer Science},
  publisher = {Springer},
  pages     = {14--29},
  year      = {2016}
}

@article{schwind2023algorithms,
  author  = {Schwind, Nicolas and Demirovi{\'c}, Emir and Inoue, Katsumi and Lagniez, Jean-Marie},
  title   = {Algorithms for Partially Robust Team Formation},
  journal = {Autonomous Agents and Multi-Agent Systems},
  volume  = {37},
  number  = {2},
  year    = {2023}
}

@article{malencia2021fair,
  author  = {Malencia, Matthew and Kumar, Vijay and Pappas, George J. and Prorok, Amanda},
  title   = {Fair Robust Assignment Using Redundancy},
  journal = {IEEE Robotics and Automation Letters},
  volume  = {6},
  number  = {2},
  pages   = {4217--4224},
  year    = {2021}
}

@inproceedings{gupta2005quorum,
  author    = {Gupta, Anupam and Maggs, Bruce M. and Oprea, Florian and Reiter, Michael K.},
  title     = {Quorum Placement in Networks to Minimize Access Delays},
  booktitle = {ACM Symposium on Principles of Distributed Computing (PODC)},
  pages     = {87--96},
  year      = {2005}
}

@misc{berger2023chasing,
  author       = {Berger, Christian and Rodrigues, L{\'i}vio and Reiser, Hans P. and Cogo, Vinicius V. and Bessani, Alysson},
  title        = {Chasing the Speed of Light: Low-Latency Planetary-Scale Adaptive {Byzantine} Consensus},
  year         = {2023},
  howpublished = {arXiv:2305.15000}
}

@misc{he2026honest,
  author       = {He, Jun and Yu, Deying},
  title        = {The Honest Quorum Problem: Epistemic {Byzantine} Fault Tolerance for Agentic Infrastructure},
  year         = {2026},
  howpublished = {arXiv:2607.16109}
}

@article{dolev1986reaching,
  author  = {Dolev, Danny and Lynch, Nancy A. and Pinter, Shlomit S. and Stark, Eugene W. and Weihl, William E.},
  title   = {Reaching Approximate Agreement in the Presence of Faults},
  journal = {Journal of the ACM},
  volume  = {33},
  number  = {3},
  pages   = {499--516},
  year    = {1986}
}

@inproceedings{stolz2016byzantine,
  author    = {Stolz, David and Wattenhofer, Roger},
  title     = {{Byzantine} Agreement with Median Validity},
  booktitle = {International Conference on Principles of Distributed Systems (OPODIS 2015)},
  series    = {LIPIcs},
  volume    = {46},
  year      = {2016}
}

@inproceedings{civit2023validity,
  author    = {Civit, Pierre and Gilbert, Seth and Guerraoui, Rachid and Komatovic, Jovan and Vidigueira, Manuel},
  title     = {On the Validity of Consensus},
  booktitle = {ACM Symposium on Principles of Distributed Computing (PODC)},
  pages     = {332--343},
  year      = {2023}
}

@misc{melnyk2018byzantine,
  author       = {Melnyk, Darya and Wang, Yuyi and Wattenhofer, Roger},
  title        = {{Byzantine} Preferential Voting},
  year         = {2018},
  howpublished = {arXiv:1803.02720}
}

@inproceedings{lorczak1989theoretical,
  author    = {Lorczak, P. R. and Caglayan, A. K. and Eckhardt, D. E.},
  title     = {A Theoretical Investigation of Generalized Voters for Redundant Systems},
  booktitle = {International Symposium on Fault-Tolerant Computing (FTCS-19)},
  pages     = {444--451},
  year      = {1989}
}

@article{knight1986experimental,
  author  = {Knight, John C. and Leveson, Nancy G.},
  title   = {An Experimental Evaluation of the Assumption of Independence in Multiversion Programming},
  journal = {IEEE Transactions on Software Engineering},
  volume  = {SE-12},
  number  = {1},
  pages   = {96--109},
  year    = {1986}
}

@misc{ron2026nversion,
  author       = {Ron, Javier and Baudry, Beno{\^i}t and Monperrus, Martin},
  title        = {N-Version Programming with Coding Agents},
  year         = {2026},
  howpublished = {arXiv:2606.20158}
}

@inproceedings{civit2021polygraph,
  author    = {Civit, Pierre and Gilbert, Seth and Gramoli, Vincent},
  title     = {Polygraph: Accountable {Byzantine} Agreement},
  booktitle = {IEEE International Conference on Distributed Computing Systems (ICDCS)},
  pages     = {403--413},
  year      = {2021}
}

@inproceedings{sheng2021bft,
  author    = {Sheng, Peiyao and Wang, Gerui and Nayak, Kartik and Kannan, Sreeram and Viswanath, Pramod},
  title     = {{BFT} Protocol Forensics},
  booktitle = {ACM SIGSAC Conference on Computer and Communications Security (CCS)},
  pages     = {1722--1743},
  year      = {2021}
}

@misc{chen2023universal,
  author       = {Chen, Xinyun and Aksitov, Renat and Alon, Uri and Ren, Jie and Xiao, Kefan and Yin, Pengcheng and Prakash, Sushant and Sutton, Charles},
  title        = {Universal Self-Consistency for Large Language Model Generation},
  year         = {2023},
  howpublished = {arXiv:2311.17311}
}

@inproceedings{jiang2023llmblender,
  author    = {Jiang, Dongfu and Ren, Xiang and Lin, Bill Yuchen},
  title     = {{LLM-Blender}: Ensembling Large Language Models with Pairwise Ranking and Generative Fusion},
  booktitle = {Annual Meeting of the Association for Computational Linguistics (ACL)},
  pages     = {14165--14178},
  year      = {2023}
}

@inproceedings{wang2025mixture,
  author    = {Wang, Junlin and Wang, Jue and Athiwaratkun, Ben and Zhang, Ce and Zou, James},
  title     = {Mixture-of-Agents Enhances Large Language Model Capabilities},
  booktitle = {International Conference on Learning Representations (ICLR)},
  year      = {2025}
}

@misc{li2025rethinking,
  author       = {Li, Wenzhe and Lin, Yong and Xia, Mengzhou and Jin, Chi},
  title        = {Rethinking Mixture-of-Agents: Is Mixing Different Large Language Models Beneficial?},
  year         = {2025},
  howpublished = {arXiv:2502.00674}
}

@misc{chen2025scoring,
  author       = {Chen, Zhijun and others},
  title        = {Scoring, Reasoning, and Selecting the Best! {E}nsembling Large Language Models via a Peer-Review Process},
  year         = {2025},
  howpublished = {arXiv:2512.23213}
}

@inproceedings{huang2025resilience,
  author    = {Huang, Jen-tse and Zhou, Jiaxu and Jin, Tailin and Zhou, Xuhui and Chen, Zixi and Wang, Wenxuan and Yuan, Youliang and Lyu, Michael R. and Sap, Maarten},
  title     = {On the Resilience of {LLM}-Based Multi-Agent Collaboration with Faulty Agents},
  booktitle = {International Conference on Machine Learning (ICML)},
  series    = {PMLR},
  volume    = {267},
  pages     = {26202--26226},
  year      = {2025}
}

@misc{berdoz2026can,
  author       = {Berdoz, Fr{\'e}d{\'e}ric and Rugli, Leonardo and Wattenhofer, Roger},
  title        = {Can {AI} Agents Agree?},
  year         = {2026},
  howpublished = {arXiv:2603.01213}
}

@misc{anand2026resilient,
  author       = {Anand, Sribalaji C. and Pappas, George J.},
  title        = {Resilient Consensus in Agentic {AI}},
  year         = {2026},
  howpublished = {arXiv:2606.15024}
}

@misc{mullner2011modern,
  author       = {M{\"u}llner, Daniel},
  title        = {Modern Hierarchical, Agglomerative Clustering Algorithms},
  year         = {2011},
  howpublished = {arXiv:1109.2378}
}

% ---- Moved unchanged from _system.bib (DEC-79)

@article{schneider1990implementing,
  title={Implementing fault-tolerant services using the state machine approach: A tutorial},
  author={Schneider, Fred B},
  journal={Computing Surveys (CSUR)},
  volume={22},
  number={4},
  pages={299--319},
  year={1990},
  publisher={ACM}
}

@article{fischer1985impossibility,
  title={Impossibility of distributed consensus with one faulty process},
  author={Fischer, Michael J and Lynch, Nancy A and Paterson, Michael S},
  journal={Journal of the ACM (JACM)},
  volume={32},
  number={2},
  pages={374--382},
  year={1985},
  publisher={ACM}
}

@inproceedings{oki1988viewstamped,
  title={Viewstamped replication: A new primary copy method to support highly-available distributed systems},
  author={Oki, Brian M and Liskov, Barbara H},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={8--17},
  year={1988},
  organization={ACM}
}

@article{castro2002practical,
  title={Practical Byzantine fault tolerance and proactive recovery},
  author={Castro, Miguel and Liskov, Barbara},
  journal={Transactions on Computer Systems (TOCS)},
  volume={20},
  number={4},
  pages={398--461},
  year={2002},
  publisher={ACM}
}

@article{martin2006fast,
  title={Fast byzantine consensus},
  author={Martin, J-P and Alvisi, Lorenzo},
  journal={Transactions on Dependable and Secure Computing},
  volume={3},
  number={3},
  pages={202--215},
  year={2006},
  publisher={IEEE}
}

@article{lamport1982byzantine,
  title={The Byzantine generals problem},
  author={Lamport, Leslie and Shostak, Robert and Pease, Marshall},
  journal={Transactions on Programming Languages and Systems (TOPLAS)},
  volume={4},
  number={3},
  pages={382--401},
  year={1982},
  publisher={ACM}
}

@article{liskov2012viewstamped,
  title={Viewstamped replication revisited},
  author={Liskov, Barbara and Cowling, James},
  year={2012}
}

@article{dwork1988consensus,
  title={Consensus in the presence of partial synchrony},
  author={Dwork, Cynthia and Lynch, Nancy and Stockmeyer, Larry},
  journal={Journal of the ACM (JACM)},
  volume={35},
  number={2},
  pages={288--323},
  year={1988},
  publisher={ACM}
}

@inproceedings{kuznetsov2021revisiting,
  title={Revisiting Optimal Resilience of Fast Byzantine Consensus},
  author={Kuznetsov, Petr and Tonkikh, Andrei and Zhang, Yan X},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={343--353},
  year={2021},
  organization={ACM}
}

@inproceedings{eischer2018latency,
  title={Latency-aware leader selection for geo-replicated Byzantine fault-tolerant systems},
  author={Eischer, Michael and Distler, Tobias},
  booktitle={Int. Conf. on Dependable Systems and Networks Workshops (DSN-W)},
  pages={140--145},
  year={2018},
  organization={IEEE}
}

@inproceedings{haeberlen2006case,
  title={The Case for Byzantine Fault Detection.},
  author={Haeberlen, Andreas and Kouznetsov, Petr and Druschel, Peter},
  booktitle={HotDep},
  year={2006}
}

@article{avizienis1985n,
  title={The N-version approach to fault-tolerant software},
  author={Avizienis, Algirdas},
  journal={IEEE Transactions on Software Engineering},
  number={12},
  pages={1491--1501},
  year={1985},
  publisher={IEEE}
}

@article{pease1980reaching,
  title={Reaching agreement in the presence of faults},
  author={Pease, Marshall and Shostak, Robert and Lamport, Leslie},
  journal={Journal of the ACM (JACM)},
  volume={27},
  number={2},
  pages={228--234},
  year={1980},
  publisher={ACM}
}

% ---- Moved unchanged from _learning.bib (DEC-79)

@article{blanchard2017machine,
  title={Machine learning with adversaries: Byzantine tolerant gradient descent},
  author={Blanchard, Peva and El Mhamdi, El Mahdi and Guerraoui, Rachid and Stainer, Julien},
  journal={Advances in neural information processing systems (NeurIPS)},
  volume={30},
  year={2017}
}

@incollection{mao2019learning,
  title={Learning scheduling algorithms for data processing clusters},
  author={Mao, Hongzi and Schwarzkopf, Malte and Venkatakrishnan, Shaileshh Bojja and Meng, Zili and Alizadeh, Mohammad},
  booktitle={Conf of the Special Interest Group on Data Communication (SIGCOMM)},
  pages={270--288},
  year={2019},
  organization={ACM}
}

@inproceedings{yin2018byzantine,
  title={Byzantine-robust distributed learning: Towards optimal statistical rates},
  author={Yin, Dong and Chen, Yudong and Kannan, Ramchandran and Bartlett, Peter},
  booktitle={Int. Confe. on Machine Learning (ICML)},
  pages={5650--5659},
  year={2018}
}

@inproceedings{chen2024blockagents,
  title={Blockagents: Towards byzantine-robust llm-based multi-agent coordination via blockchain},
  author={Chen, Bei and Li, Gaolei and Lin, Xi and Wang, Zheng and Li, Jianhua},
  booktitle={Turing Award Celebration Conf.},
  pages={187--192},
  year={2024},
  organization={ACM}
}

@article{luo2025weighted,
  title={A weighted byzantine fault tolerance consensus driven trusted multiple large language models network},
  author={Luo, Haoxiang and Sun, Gang and Liu, Yinqiu and Zhao, Dongcheng and Niyato, Dusit and Yu, Hongfang and Dustdar, Schahram},
  journal={Transactions on Cognitive Communications and Networking},
  year={2025},
  publisher={IEEE}
}

@article{jo2025byzantine,
  title={Byzantine-Robust Decentralized Coordination of LLM Agents},
  author={Jo, Yongrae and Park, Chanik},
  journal={arXiv preprint arXiv:2507.14928},
  year={2025}
}

@inproceedings{smit2024should,
  title={Should we be going MAD? A Look at Multi-Agent Debate Strategies for LLMs},
  author={Smit, Andries Petrus and Grinsztajn, Nathan and Duckworth, Paul and Barrett, Thomas D and Pretorius, Arnu},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  pages={45883--45905},
  year={2024}
}
```

---

## `_system.bib` (modified)

13 entries moved unchanged to `_framework.bib` (DEC-79), because the rewrite newly cites them; nothing else changed. This folder's copy now differs from the master copy by those entries.

### `_system.bib`, change 1 of 13

Original lines 447–457 removed; nothing replaces them (between lines 446 and 447 of the final file).

**Original**

```bibtex
@article{schneider1990implementing,
  title={Implementing fault-tolerant services using the state machine approach: A tutorial},
  author={Schneider, Fred B},
  journal={Computing Surveys (CSUR)},
  volume={22},
  number={4},
  pages={299--319},
  year={1990},
  publisher={ACM}
}

```

### `_system.bib`, change 2 of 13

Original lines 480–490 removed; nothing replaces them (between lines 468 and 469 of the final file).

**Original**

```bibtex
@article{fischer1985impossibility,
  title={Impossibility of distributed consensus with one faulty process},
  author={Fischer, Michael J and Lynch, Nancy A and Paterson, Michael S},
  journal={Journal of the ACM (JACM)},
  volume={32},
  number={2},
  pages={374--382},
  year={1985},
  publisher={ACM}
}

```

### `_system.bib`, change 3 of 13

Original lines 587–595 removed; nothing replaces them (between lines 564 and 565 of the final file).

**Original**

```bibtex
@inproceedings{oki1988viewstamped,
  title={Viewstamped replication: A new primary copy method to support highly-available distributed systems},
  author={Oki, Brian M and Liskov, Barbara H},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={8--17},
  year={1988},
  organization={ACM}
}

```

### `_system.bib`, change 4 of 13

Original lines 816–826 removed; nothing replaces them (between lines 784 and 785 of the final file).

**Original**

```bibtex
@article{castro2002practical,
  title={Practical Byzantine fault tolerance and proactive recovery},
  author={Castro, Miguel and Liskov, Barbara},
  journal={Transactions on Computer Systems (TOCS)},
  volume={20},
  number={4},
  pages={398--461},
  year={2002},
  publisher={ACM}
}

```

### `_system.bib`, change 5 of 13

Original lines 877–887 removed; nothing replaces them (between lines 834 and 835 of the final file).

**Original**

```bibtex
@article{martin2006fast,
  title={Fast byzantine consensus},
  author={Martin, J-P and Alvisi, Lorenzo},
  journal={Transactions on Dependable and Secure Computing},
  volume={3},
  number={3},
  pages={202--215},
  year={2006},
  publisher={IEEE}
}

```

### `_system.bib`, change 6 of 13

Original lines 1065–1075 removed; nothing replaces them (between lines 1011 and 1012 of the final file).

**Original**

```bibtex
@article{lamport1982byzantine,
  title={The Byzantine generals problem},
  author={Lamport, Leslie and Shostak, Robert and Pease, Marshall},
  journal={Transactions on Programming Languages and Systems (TOPLAS)},
  volume={4},
  number={3},
  pages={382--401},
  year={1982},
  publisher={ACM}
}

```

### `_system.bib`, change 7 of 13

Original lines 1567–1572 removed; nothing replaces them (between lines 1502 and 1503 of the final file).

**Original**

```bibtex
@article{liskov2012viewstamped,
  title={Viewstamped replication revisited},
  author={Liskov, Barbara and Cowling, James},
  year={2012}
}

```

### `_system.bib`, change 8 of 13

Original lines 1606–1616 removed; nothing replaces them (between lines 1535 and 1536 of the final file).

**Original**

```bibtex
@article{dwork1988consensus,
  title={Consensus in the presence of partial synchrony},
  author={Dwork, Cynthia and Lynch, Nancy and Stockmeyer, Larry},
  journal={Journal of the ACM (JACM)},
  volume={35},
  number={2},
  pages={288--323},
  year={1988},
  publisher={ACM}
}

```

### `_system.bib`, change 9 of 13

Original lines 1646–1654 removed; nothing replaces them (between lines 1564 and 1565 of the final file).

**Original**

```bibtex
@inproceedings{kuznetsov2021revisiting,
  title={Revisiting Optimal Resilience of Fast Byzantine Consensus},
  author={Kuznetsov, Petr and Tonkikh, Andrei and Zhang, Yan X},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={343--353},
  year={2021},
  organization={ACM}
}

```

### `_system.bib`, change 10 of 13

Original lines 2228–2236 removed; nothing replaces them (between lines 2137 and 2138 of the final file).

**Original**

```bibtex
@inproceedings{eischer2018latency,
  title={Latency-aware leader selection for geo-replicated Byzantine fault-tolerant systems},
  author={Eischer, Michael and Distler, Tobias},
  booktitle={Int. Conf. on Dependable Systems and Networks Workshops (DSN-W)},
  pages={140--145},
  year={2018},
  organization={IEEE}
}

```

### `_system.bib`, change 11 of 13

Original lines 2318–2324 removed; nothing replaces them (between lines 2218 and 2219 of the final file).

**Original**

```bibtex
@inproceedings{haeberlen2006case,
  title={The Case for Byzantine Fault Detection.},
  author={Haeberlen, Andreas and Kouznetsov, Petr and Druschel, Peter},
  booktitle={HotDep},
  year={2006}
}

```

### `_system.bib`, change 12 of 13

Original lines 2425–2434 removed; nothing replaces them (between lines 2318 and 2319 of the final file).

**Original**

```bibtex
@article{avizienis1985n,
  title={The N-version approach to fault-tolerant software},
  author={Avizienis, Algirdas},
  journal={IEEE Transactions on Software Engineering},
  number={12},
  pages={1491--1501},
  year={1985},
  publisher={IEEE}
}

```

### `_system.bib`, change 13 of 13

Original lines 2662–2672 removed; nothing replaces them (between lines 2545 and 2546 of the final file).

**Original**

```bibtex
@article{pease1980reaching,
  title={Reaching agreement in the presence of faults},
  author={Pease, Marshall and Shostak, Robert and Lamport, Leslie},
  journal={Journal of the ACM (JACM)},
  volume={27},
  number={2},
  pages={228--234},
  year={1980},
  publisher={ACM}
}

```

### Final state of `_system.bib`

```bibtex
%Fault tolerance + Cloud
@article{corbett2013spanner,
  title={Spanner: Google's globally distributed database},
  author={Corbett, James C and Dean, Jeffrey and Epstein, Michael and Fikes, Andrew and Frost, Christopher and Furman, Jeffrey John and Ghemawat, Sanjay and Gubarev, Andrey and Heiser, Christopher and Hochschild, Peter},
  journal={Transactions on Computer Systems (TOCS)},
  volume={31},
  number={3},
  pages={8},
  year={2013},
  publisher={ACM}
}

@inproceedings{glendenning2011scalable,
  title={Scalable consistency in Scatter},
  author={Glendenning, Lisa and Beschastnikh, Ivan and Krishnamurthy, Arvind and Anderson, Thomas},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={15--28},
  year={2011},
  organization={ACM}
}


@inproceedings{baker2011megastore,
  title={Megastore: Providing scalable, highly available storage for interactive services},
  author={Baker, Jason and Bond, Chris and Corbett, James C and Furman, JJ and Khorlin, Andrey and Larson, James and Leon, Jean-Michel and Li, Yawei and Lloyd, Alexander and Yushprakh, Vadim},
  booktitle={Conf. on Innovative Data Systems Research (CIDR)},
  year={2011}
}

@article{mahmoud2013low,
  title={Low-latency multi-datacenter databases using replicated commit},
  author={Mahmoud, Hatem and Nawab, Faisal and Pucher, Alexander and Agrawal, Divyakant and El Abbadi, Amr},
  journal={Proc. of the VLDB Endowment},
  volume={6},
  number={9},
  pages={661--672},
  year={2013},
  publisher={VLDB Endowment}
}

@article{patterson2012serializability,
  title={Serializability, not serial: Concurrency control and availability in multi-datacenter datastores},
  author={Patterson, Stacy and Elmore, Aaron J and Nawab, Faisal and Agrawal, Divyakant and El Abbadi, Amr},
  journal={Proc. of the VLDB Endowment},
  volume={5},
  number={11},
  pages={1459--1470},
  year={2012},
  publisher={VLDB Endowment}
}

@article{agrawal2015taxonomy,
  title={A Taxonomy of Partitioned Replicated Cloud-based Database Systems.},
  author={Agrawal, Divy and El Abbadi, Amr and Salem, Kenneth},
  journal={IEEE Data Eng. Bull.},
  volume={38},
  number={1},
  pages={4--9},
  year={2015}
}

@inproceedings{nawab2015minimizing,
  title={Minimizing commit latency of transactions in geo-replicated data stores},
  author={Nawab, Faisal and Arora, Vaibhav and Agrawal, Divyakant and El Abbadi, Amr},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={1279--1294},
  year={2015},
  organization={ACM}
}

@inproceedings{pavlo2012skew,
  title={Skew-aware automatic database partitioning in shared-nothing, parallel OLTP systems},
  author={Pavlo, Andrew and Curino, Carlo and Zdonik, Stanley},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={61--72},
  year={2012},
  organization={ACM}
}

@article{kallman2008h,
  title={H-store: a high-performance, distributed main memory transaction processing system},
  author={Kallman, Robert and Kimura, Hideaki and Natkins, Jonathan and Pavlo, Andrew and Rasin, Alexander and Zdonik, Stanley and Jones, Evan PC and Madden, Samuel and Stonebraker, Michael and Zhang, Yang},
  journal={Proc. of the VLDB Endowment},
  volume={1},
  number={2},
  pages={1496--1499},
  year={2008},
  publisher={VLDB Endowment}
}

@article{taft2014store,
  title={E-store: Fine-grained elastic partitioning for distributed transaction processing systems},
  author={Taft, Rebecca and Mansour, Essam and Serafini, Marco and Duggan, Jennie and Elmore, Aaron J and Aboulnaga, Ashraf and Pavlo, Andrew and Stonebraker, Michael},
  journal={Proc. of the VLDB Endowment},
  volume={8},
  number={3},
  pages={245--256},
  year={2014},
  publisher={VLDB Endowment}
}

@article{decandia2007dynamo,
  title={Dynamo: Amazon's highly available key-value store},
  author={DeCandia, Giuseppe and Hastorun, Deniz and Jampani, Madan and Kakulapati, Gunavardhan and Lakshman, Avinash and Pilchin, Alex and Sivasubramanian, Swaminathan and Vosshall, Peter and Vogels, Werner},
  journal={Operating Systems Review (OSR)},
  volume={41},
  number={6},
  pages={205--220},
  year={2007},
  publisher={ACM}
}

@inproceedings{bronson2013tao,
  title={TAO: Facebook's Distributed Data Store for the Social Graph},
  author={Bronson, Nathan and Amsden, Zach and Cabrera, George and Chakka, Prasad and Dimov, Peter and Ding, Hui and Ferris, Jack and Giardullo, Anthony and Kulkarni, Sachin and Li, Harry},
  booktitle={Annual Technical Conf. (ATC)},
  pages={49--60},
  year={2013},
  organization={USENIX Association}
}

@inproceedings{gray1996dangers,
  title={The dangers of replication and a solution},
  author={Gray, Jim and Helland, Pat and O'Neil, Patrick and Shasha, Dennis},
  booktitle={SIGMOD Int. Conf. on Management of data},
  pages={173--182},
  year={1996},
  organization={ACM}
}

@inproceedings{holliday1999database,
  title={Database replication: If you must be lazy, be consistent},
  author={Holliday, JoAnne and Agrawal, Divyakant and El Abbadi, Amr},
  booktitle={Symposium on Reliable Distributed Systems (SRDS)},
  pages={304--305},
  year={1999},
  organization={IEEE}
}

@inproceedings{breitbart1999update,
  title={Update propagation protocols for replicated databates},
  author={Breitbart, Yuri and Komondoor, Raghavan and Rastogi, Rajeev and Seshadri, S and Silberschatz, Avi},
  booktitle={SIGMOD Int. Conf. on Management of data},
  pages={97--108},
  year={1999},
  organization={ACM}
}

@inproceedings{kapritsos2012all,
  title={All about Eve: Execute-Verify Replication for Multi-Core Servers.},
  author={Kapritsos, Manos and Wang, Yang and Quema, Vivien and Clement, Allen and Alvisi, Lorenzo and Dahlin, Mike and others},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  volume={12},
  pages={237--250},
  year={2012},
  organization={USENIX Association}
}

@article{faleiro2017high,
  title={High performance transactions via early write visibility},
  author={Faleiro, Jose M and Abadi, Daniel J and Hellerstein, Joseph M},
  journal={Proc. of the VLDB Endowment},
  volume={10},
  number={5},
  pages={613--624},
  year={2017},
  publisher={VLDB Endowment}
}

@article{bernstein1981concurrency,
  title={Concurrency control in distributed database systems},
  author={Bernstein, Philip A and Goodman, Nathan},
  journal={Computing Surveys (CSUR)},
  volume={13},
  number={2},
  pages={185--221},
  year={1981},
  publisher={ACM}
}

@article{bernstein1983multiversion,
  title={Multiversion concurrency control—theory and algorithms},
  author={Bernstein, Philip A and Goodman, Nathan},
  journal={Transactions on Database Systems (TODS)},
  volume={8},
  number={4},
  pages={465--483},
  year={1983},
  publisher={ACM}
}

@article{kung1981optimistic,
  title={On optimistic methods for concurrency control},
  author={Kung, Hsiang-Tsung and Robinson, John T},
  journal={Transactions on Database Systems (TODS)},
  volume={6},
  number={2},
  pages={213--226},
  year={1981},
  publisher={ACM}
}

@article{yao2015dgcc,
  title={Dgcc: A new dependency graph based concurrency control protocol for multicore database systems},
  author={Yao, Chang and Agrawal, Divyakant and Chang, Pengfei and Chen, Gang and Ooi, Beng Chin and Wong, Weng-Fai and Zhang, Meihui},
  journal={arXiv preprint arXiv:1503.03642},
  year={2015}
}

@book{cachin2011introduction,
  title={Introduction to reliable and secure distributed programming},
  author={Cachin, Christian and Guerraoui, Rachid and Rodrigues, Lu{\'\i}s},
  year={2011},
  publisher={Springer Science \& Business Media}
}

@article{zhang2010cloud,
  title={Cloud computing: state-of-the-art and research challenges},
  author={Zhang, Qi and Cheng, Lu and Boutaba, Raouf},
  journal={Journal of internet services and applications},
  volume={1},
  number={1},
  pages={7--18},
  year={2010},
  publisher={Springer}
}

@inproceedings{nawab2018dpaxos,
  title={Dpaxos: Managing data closer to users for low-latency and mobile applications},
  author={Nawab, Faisal and Agrawal, Divyakant and El Abbadi, Amr},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={1221--1236},
  year={2018},
  organization={ACM}
}

@inproceedings{zakhary2018global,
  title={Global-Scale Placement of Transactional Data Stores.},
  author={Zakhary, Victor and Nawab, Faisal and Agrawal, Divy and El Abbadi, Amr},
  booktitle={Int. Conf. on Extending Database Technology (EDBT)},
  pages={385--396},
  year={2018}
}

@article{maiyya2019unifying,
  title={Unifying consensus and atomic commitment for effective cloud data management},
  author={Maiyya, Sujaya and Nawab, Faisal and Agrawal, Divyakant and El Abbadi, Amr},
  journal={Proceedings of the VLDB Endowment},
  volume={12},
  number={5},
  pages={611--623},
  year={2019},
  publisher={VLDB Endowment}
}

@article{armbrust2010view,
  title={A view of cloud computing},
  author={Armbrust, Michael and Fox, Armando and Griffith, Rean and Joseph, Anthony D and Katz, Randy and Konwinski, Andy and Lee, Gunho and Patterson, David and Rabkin, Ariel and Stoica, Ion and others},
  journal={Communications of the ACM},
  volume={53},
  number={4},
  pages={50--58},
  year={2010},
  publisher={ACM}
}

@inproceedings{el1985availability,
  title={Availability in partitioned replicated databases},
  author={El Abbadi, Amr and Toueg, Sam},
  booktitle={SIGACT-SIGMOD symposium on Principles of database systems},
  pages={240--251},
  year={1986},
  organization={ACM}
}

@article{bernstein1987concurrency,
  title={Concurrency control and recovery in database systems},
  author={Bernstein, Philip A and Hadzilacos, Vassos and Goodman, Nathan},
  year={1987},
  publisher={Addison-Wesley Pub. Co. Inc., Reading, MA}
}

@article{bernstein1979formal,
  title={Formal aspects of serializability in database concurrency control},
  author={Bernstein, Philip A. and Shipman, David W. and Wong, Wing S.},
  journal={Transactions on Software Engineering},
  number={3},
  pages={203--216},
  year={1979},
  publisher={IEEE}
}

@inproceedings{buasescu2012robust,
  title={Robust data sharing with key-value stores},
  author={B{\u{a}}sescu, Cristina and Cachin, Christian and Eyal, Ittay and Haas, Robert and Sorniotti, Alessandro and Vukoli{\'c}, Marko and Zachevsky, Ido},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={1--12},
  year={2012},
  organization={IEEE}
}

@inproceedings{thomson2012calvin,
  title={Calvin: fast distributed transactions for partitioned database systems},
  author={Thomson, Alexander and Diamond, Thaddeus and Weng, Shu-Chun and Ren, Kun and Shao, Philip and Abadi, Daniel J},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={1--12},
  year={2012},
  organization={ACM}
}

@inproceedings{wu2013spanstore,
  title={Spanstore: Cost-effective geo-replicated storage spanning multiple cloud services},
  author={Wu, Zhe and Butkiewicz, Michael and Perkins, Dorian and Katz-Bassett, Ethan and Madhyastha, Harsha V},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={292--308},
  year={2013},
  organization={ACM}
}

@article{bessani2013depsky,
  title={DepSky: dependable and secure storage in a cloud-of-clouds},
  author={Bessani, Alysson and Correia, Miguel and Quaresma, Bruno and Andr{\'e}, Fernando and Sousa, Paulo},
  journal={Transactions on Storage (TOS)},
  volume={9},
  number={4},
  pages={12},
  year={2013},
  publisher={ACM}
}

@inproceedings{mu2016consolidating,
  title={Consolidating concurrency control and consensus for commits under conflicts},
  author={Mu, Shuai and Nelson, Lamont and Lloyd, Wyatt and Li, Jinyang},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={517--532},
  year={2016},
  organization={USENIX Association}
}

@inproceedings{yan2018carousel,
  title={Carousel: Low-latency transaction processing for globally-distributed data},
  author={Yan, Xinan and Yang, Linguan and Zhang, Hongbo and Lin, Xiayue Charles and Wong, Bernard and Salem, Kenneth and Brecht, Tim},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={231--243},
  year={2018},
  organization={ACM}
}

@article{zhang2018building,
  title={Building consistent transactions with inconsistent replication},
  author={Zhang, Irene and Sharma, Naveen Kr and Szekeres, Adriana and Krishnamurthy, Arvind and Ports, Dan RK},
  journal={Transactions on Computer Systems (TOCS)},
  volume={35},
  number={4},
  pages={1--37},
  year={2018},
  publisher={ACM}
}

@inproceedings{prasaad2020handling,
  title={Handling Highly Contended OLTP Workloads Using Fast Dynamic Partitioning},
  author={Prasaad, Guna and Cheung, Alvin and Suciu, Dan},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={527--542},
  year={2020},
  organization={ACM}
}

@inproceedings{zamanian2020chiller,
  title={Chiller: Contention-centric Transaction Execution and Data Partitioning for Modern Networks},
  author={Zamanian, Erfan and Shun, Julian and Binnig, Carsten and Kraska, Tim},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={511--526},
  year={2020},
  organization={ACM}
}

@inproceedings{bessani2014scfs,
  title={SCFS: A Shared Cloud-backed File System.},
  author={Bessani, Alysson Neves and Mendes, Ricardo and Oliveira, Tiago and Neves, Nuno Ferreira and Correia, Miguel and Pasin, Marcelo and Verissimo, Paulo},
  booktitle={Annual Technical Conf. (ATC)},
  pages={169--180},
  year={2014},
  organization={USENIX Association}
}

@inproceedings{alzain2012cloud,
  title={Cloud computing security: from single to multi-clouds},
  author={AlZain, Mohammed A and Pardede, Eric and Soh, Ben and Thom, James A},
  booktitle={Hawaii Int. Conf. on System Science (HICSS)},
  pages={5490--5499},
  year={2012},
  organization={IEEE}
}

@article{cachin2009trusting,
  title={Trusting the cloud},
  author={Cachin, Christian and Keidar, Idit and Shraer, Alexander},
  journal={Sigact News},
  volume={40},
  number={2},
  pages={81--86},
  year={2009},
  publisher={ACM}
}

@inproceedings{gunawi2016does,
  title={Why does the cloud stop computing?: Lessons from hundreds of service outages},
  author={Gunawi, Haryadi S and Hao, Mingzhe and Suminto, Riza O and Laksono, Agung and Satria, Anang D and Adityatama, Jeffry and Eliazar, Kurnia J},
  booktitle={Symposium on Cloud Computing (SoCC)},
  pages={1--16},
  year={2016},
  organization={ACM}
}

@inproceedings{alzain2011mcdb,
  title={MCDB: Using multi-clouds to ensure security in cloud computing},
  author={AlZain, Mohammed A and Soh, Ben and Pardede, Eric},
  booktitle={Int. Conf. on Dependable, autonomic and secure computing (DASC)},
  pages={784--791},
  year={2011},
  organization={IEEE}
}

@article{schneider1982synchronization,
  title={Synchronization in distributed programs},
  author={Schneider, Fred B},
  journal={Transactions on Programming Languages and Systems (TOPLAS)},
  volume={4},
  number={2},
  pages={125--148},
  year={1982},
  publisher={ACM}
}

@article{lamport2006lower,
  title={Lower bounds for asynchronous consensus},
  author={Lamport, Leslie},
  journal={Distributed Computing},
  volume={19},
  number={2},
  pages={104--125},
  year={2006},
  publisher={Springer}
}

@article{eswaran1976notions,
  title={The notions of consistency and predicate locks in a database system},
  author={Eswaran, Kapali P. and Gray, Jim N and Lorie, Raymond A. and Traiger, Irving L.},
  journal={Communications of the ACM},
  volume={19},
  number={11},
  pages={624--633},
  year={1976},
  publisher={ACM}
}

@article{lamport1978time,
  title={Time, clocks, and the ordering of events in a distributed system},
  author={Lamport, Leslie},
  journal={Communications of the ACM},
  volume={21},
  number={7},
  pages={558--565},
  year={1978},
  publisher={ACM}
}

@inproceedings{correia2012practical,
  title={Practical Hardening of Crash-Tolerant Systems.},
  author={Correia, Miguel and Ferro, Daniel G{\'o}mez and Junqueira, Flavio Paiva and Serafini, Marco},
  booktitle={Annual Technical Conf. (ATC)},
  volume={12},
  year={2012},
  organization={USENIX Association}
}

@inproceedings{amiri2020modern,
  title={Modern Large-Scale Data Management Systems after 40 Years of Consensus},
  author={Amiri, Mohammad Javad and Agrawal, Divyakant and El Abbadi, Amr},
  booktitle={Int. Conf. on Data Engineering (ICDE)},
  pages={1794--1797},
  year={2020},
  organization={IEEE}
}

@inproceedings{chen2022declarative,
  title={Declarative Smart Contracts},
  author={Chen, Haoxian and Whitters, Gerald and Amiri, Mohammad Javad and Wang, Yuepeng and Loo, Boon Thau},
  booktitle={Joint Meeting on European Software Engineering Conf. and Symposium on the Foundations of Software Engineering (ESEC/FSE)},
  pages={281--293},
  year={2022},
  organization={ACM}
}

@book{lynch1996distributed,
  title={Distributed algorithms},
  author={Lynch, Nancy A},
  year={1996},
  publisher={Elsevier}
}

@incollection{reiter1995rampart,
  title={The Rampart toolkit for building high-integrity services},
  author={Reiter, Michael K},
  booktitle={Theory and Practice in Distributed Sys.},
  pages={99--110},
  year={1995},
  publisher={Springer}
}

@inproceedings{moser1999eternal,
  title={The Eternal system: An architecture for enterprise applications},
  author={Moser, Louise E and Melliar-Smith, Peter M and Narasimhan, Priya and Tewksbury, Lauren A and Kalogeraki, Vana},
  booktitle={Int. Enterprise Distributed Object Computing Conf. (EDOC)},
  pages={214--222},
  year={1999},
  organization={IEEE}
}

@article{birman1985implementing,
  title={Implementing fault-tolerant distributed objects},
  author={Birman, Kenneth P and Joseph, Thomas A and Raeuchle, Thomas and El Abbadi, Amr},
  journal={Trans. on Software Engineering},
  number={6},
  pages={502--508},
  year={1985},
  publisher={IEEE}
}


@article{cachin2005random,
  title={Random oracles in Constantinople: Practical asynchronous Byzantine agreement using cryptography},
  author={Cachin, Christian and Kursawe, Klaus and Shoup, Victor},
  journal={Journal of Cryptology},
  volume={18},
  number={3},
  pages={219--246},
  year={2005},
  publisher={Springer}
}

@article{lamport1978implementation,
  title={The implementation of reliable distributed multiprocess systems},
  author={Lamport, Leslie},
  journal={Computer Networks (1976)},
  volume={2},
  number={2},
  pages={95--114},
  year={1978},
  publisher={Elsevier}
}

@article{lamport2001paxos,
  title={Paxos made simple},
  author={Lamport, Leslie},
  journal={ACM Sigact News},
  volume={32},
  number={4},
  pages={18--25},
  year={2001},
  organization={ACM}
}

@article{van2014vive,
  title={Vive la diff{\'e}rence: Paxos vs. viewstamped replication vs. zab},
  author={Van Renesse, Robbert and Schiper, Nicolas and Schneider, Fred B},
  journal={IEEE Transactions on Dependable and Secure Computing},
  volume={12},
  number={4},
  pages={472--484},
  year={2014},
  publisher={IEEE}
}

@inproceedings{ongaro2014search,
  title={In search of an understandable consensus algorithm},
  author={Ongaro, Diego and Ousterhout, John K},
  booktitle={Annual Technical Conf. (ATC)},
  pages={305--319},
  year={2014},
  organization={USENIX Association}
}

@inproceedings{kihlstrom1998securering,
  title={The SecureRing protocols for securing group communication},
  author={Kihlstrom, Kim Potter and Moser, Louise E and Melliar-Smith, P Michael},
  booktitle={Hawaii Int. Conf. on System Sciences (HICSS)},
  volume={3},
  pages={317--326},
  year={1998},
  organization={IEEE}
}

@inproceedings{reiter1994secure,
  title={Secure agreement protocols: Reliable and atomic group multicast in Rampart},
  author={Reiter, Michael K},
  booktitle={Conf. on Computer and Communications Security (CCS)},
  pages={68--80},
  year={1994},
  organization={ACM}
}

@article{bracha1985asynchronous,
  title={Asynchronous consensus and broadcast protocols},
  author={Bracha, Gabriel and Toueg, Sam},
  journal={Journal of the ACM (JACM)},
  volume={32},
  number={4},
  pages={824--840},
  year={1985},
  publisher={ACM}
}

@inproceedings{reiser2007hypervisor,
  title={Hypervisor-based efficient proactive recovery},
  author={Reiser, Hans P and Kapitza, Rudiger},
  booktitle={Int. Symposium on Reliable Distributed Systems (SRDS)},
  pages={83--92},
  year={2007},
  organization={IEEE}
}

@article{lamport2006fast,
  title={Fast paxos},
  author={Lamport, Leslie},
  journal={Distributed Computing},
  volume={19},
  number={2},
  pages={79--103},
  year={2006},
  publisher={Springer}
}

@inproceedings{brasileiro2001consensus,
  title={Consensus in one communication step},
  author={Brasileiro, F. and Greve, F. and Most{\'e}faoui, A. and Raynal, M.},
  booktitle={Int. Conf. on Parallel Computing Technologies (PaCT)},
  pages={42--50},
  year={2001},
  organization={Springer}
}

@inproceedings{lamport2004cheap,
  title={Cheap paxos},
  author={Lamport, Leslie and Massa, Mike},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={307--314},
  year={2004},
  organization={IEEE}
}

@inproceedings{thambidurai1988interactive,
  title={Interactive consistency with multiple failure modes},
  author={Thambidurai, Philip and Park, You-Keun and others},
  booktitle={Symposium on Reliable Distributed Systems (SRDS)},
  pages={93--100},
  year={1988},
  organization={IEEE}
}

@article{meyer1991consensus,
  title={Consensus with dual failure modes},
  author={Meyer, Fred J. and Pradhan, Dhiraj K.},
  journal={Transactions on Parallel and Distributed Systems},
  number={2},
  pages={214--222},
  year={1991},
  publisher={IEEE}
}

@article{siu1996note,
  title={A note on consensus on dual failure modes},
  author={Siu, Hin-Sing and Chin, Yeh-Hao and Yang, Wei-Pang},
  journal={Transactions on Parallel and Distributed Systems},
  volume={7},
  number={3},
  pages={225--230},
  year={1996},
  publisher={IEEE}
}

@article{wang2011achieving,
  title={Achieving efficient agreement within a dual-failure cloud-computing environment},
  author={Wang, Shun-Sheng and Yan, Kuo-Qin and Wang, Shu-Ching},
  journal={Expert Systems with Applications},
  volume={38},
  number={1},
  pages={906--915},
  year={2011},
  publisher={Elsevier}
}

@article{amin2015review,
  title={Review on fault tolerance techniques in cloud computing},
  author={Amin, Zeeshan and Singh, Harshpreet and Sethi, Nisha},
  journal={Int. Journal of Computer Applications},
  volume={116},
  number={18},
  year={2015},
  publisher={Foundation of Computer Science}
}

@inproceedings{dobre2014hybris,
  title={Hybris: Robust hybrid cloud storage},
  author={Dobre, Dan and Viotti, Paolo and Vukoli{\'c}, Marko},
  booktitle={Symposium on Cloud Computing (SoCC)},
  pages={1--14},
  year={2014},
  organization={ACM}
}

@inproceedings{clement2009upright,
  title={Upright cluster services},
  author={Clement, Allen and Kapritsos, Manos and Lee, Sangmin and Wang, Yang and Alvisi, Lorenzo and Dahlin, Mike and Riche, Taylor},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={277--290},
  year={2009},
  organization={ACM}
}

@inproceedings{el1985efficient,
  title={An efficient, fault-tolerant protocol for replicated data management},
  author={El Abbadi, Amr and Skeen, Dale and Cristian, Flaviu},
  booktitle={SIGACT-SIGMOD symposium on Principles of database systems},
  pages={215--229},
  year={1985},
  organization={ACM}
}

@inproceedings{amiri2020seemore,
  title={See{M}o{R}e: A fault-tolerant protocol for hybrid cloud environments},
  author={Amiri, Mohammad Javad and Maiyya, Sujaya and Agrawal, Divyakant and El Abbadi, Amr},
  booktitle={Int. Conf. on Data Engineering (ICDE)},
  pages={1345--1356},
  year={2020},
  organization={IEEE}
}

@inproceedings{amiri2023ziziphus,
  title={Ziziphus: Scalable Data Management Across Byzantine Edge Servers},
  author={Amiri, Mohammad Javad and Maiyya, Sujaya and Shu, Daniel and Agrawal, Divyakant and El Abbadi, Amr},
  booktitle={Int. Conf. on Data Engineering (ICDE)},
  pages={490--502},
  year={2023},
  organization={IEEE}
}

@article{nagda2024rashnu,
  title={Rashnu: Data-Dependent Order-Fairness},
  author={Nagda, Heena and Singhal, Shubhendra Pal and Amiri, Mohammad Javad and Loo, Boon Thau},
  journal={Proceedings of the VLDB Endowment},
  volume={17},
  number={9},
  pages={2335--2348},
  year={2024},
  publisher={VLDB Endowment}
}

@inproceedings{nagda2026dag,
  title={DAG of DAGs: Order-Fairness Made Practical},
  author={Nagda, Heena and  Sankhe, Sidharth and Sinha, Sakshi and Attarha, Keon and Amiri, Mohammad Javad and Loo, Boon Thau},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  year={2026},
  organization={ACM}
}


@inproceedings{gupta2023chemistry,
  title={Chemistry behind Agreement},
  author={Gupta, Suyash and Amiri, Mohammad Javad and Sadoghi, Mohammad},
  booktitle={Conf. on Innovative Data Systems Research (CIDR)},
  year={2023},
}

@inproceedings{castro1999practical,
  title={Practical Byzantine fault tolerance},
  author={Castro, Miguel and Liskov, Barbara},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={173--186},
  year={1999},
  organization={USENIX Association}
}

@article{kotla2007zyzzyva,
  title={Zyzzyva: speculative byzantine fault tolerance},
  author={Kotla, Ramakrishna and Alvisi, Lorenzo and Dahlin, Mike and Clement, Allen and Wong, Edmund},
  journal={Operating Systems Review (OSR)},
  volume={41},
  number={6},
  pages={45--58},
  year={2007},
  publisher={ACM SIGOPS}
}

@inproceedings{malkhi2019flexible,
  title={Flexible byzantine fault tolerance},
  author={Malkhi, Dahlia and Nayak, Kartik and Ren, Ling},
  booktitle={Conf. on Computer and Communications Security (CCS)},
  pages={1041--1053},
  year={2019},
  organization={ACM}
}

@article{yin2003separating,
  title={Separating agreement from execution for byzantine fault tolerant services},
  author={Yin, Jian and Martin, Jean-Philippe and Venkataramani, Arun and Alvisi, Lorenzo and Dahlin, Mike},
  journal={Operating Systems Review (OSR)},
  volume={37},
  number={5},
  pages={253--267},
  year={2003},
  publisher={ACM SIGOPS}
}

@inproceedings{clement2009making,
  title={Making Byzantine Fault Tolerant Systems Tolerate Byzantine Faults.},
  author={Clement, Allen and Wong, Edmund L and Alvisi, Lorenzo and Dahlin, Michael and Marchetti, Mirco},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  volume={9},
  pages={153--168},
  year={2009},
  organization={USENIX Association}
}

@inproceedings{liu2016xft,
  title={XFT: Practical Fault Tolerance beyond Crashes.},
  author={Liu, Shengyun and Viotti, Paolo and Cachin, Christian and Qu{\'e}ma, Vivien and Vukolic, Marko},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={485--500},
  year={2016},
  organization={USENIX Association}
}

@inproceedings{yin2019hotstuff,
  title={HotStuff: BFT consensus with linearity and responsiveness},
  author={Yin, Maofan and Malkhi, Dahlia and Reiter, Michael K and Gueta, Guy Golan and Abraham, Ittai},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={347--356},
  year={2019},
  organization={ACM}
}

@inproceedings{abraham2020sync,
  title={Sync hotstuff: Simple and practical synchronous state machine replication},
  author={Abraham, Ittai and Malkhi, Dahlia and Nayak, Kartik and Ren, Ling and Yin, Maofan},
  booktitle={Symposium on Security and Privacy (SP)},
  pages={106--118},
  year={2020},
  organization={IEEE}
}

@article{malkhi2023hotstuff,
  title={HotStuff-2: Optimal Two-Phase Responsive BFT},
  author={Malkhi, Dahlia and Nayak, Kartik},
  journal={Cryptology ePrint Archive},
  year={2023}
}

@article{castro2003base,
  title={BASE: Using abstraction to improve fault tolerance},
  author={Castro, Miguel and Rodrigues, Rodrigo and Liskov, Barbara},
  journal={Transactions on Computer Systems (TOCS)},
  volume={21},
  number={3},
  pages={236--269},
  year={2003},
  publisher={ACM}
}

@inproceedings{cowling2006hq,
  title={HQ replication: A hybrid quorum protocol for Byzantine fault tolerance},
  author={Cowling, James and Myers, Daniel and Liskov, Barbara and Rodrigues, Rodrigo and Shrira, Liuba},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={177--190},
  year={2006},
  organization={USENIX Association}
}

@inproceedings{correia2004tolerate,
  title={How to tolerate half less one Byzantine nodes in practical distributed systems},
  author={Correia, Miguel and Neves, Nuno Ferreira and Verissimo, Paulo},
  booktitle={Int. Symposium on Reliable Distributed Systems (SRDS)},
  pages={174--183},
  year={2004},
  organization={IEEE}
}

@article{veronese2013efficient,
  title={Efficient byzantine fault-tolerance},
  author={Veronese, Giuliana Santos and Correia, Miguel and Bessani, Alysson Neves and Lung, Lau Cheuk and Verissimo, Paulo},
  journal={Transactions on Computers},
  volume={62},
  number={1},
  pages={16--30},
  year={2013},
  publisher={IEEE}
}

@inproceedings{kapitza2012cheapbft,
  title={CheapBFT: resource-efficient byzantine fault tolerance},
  author={Kapitza, R{\"u}diger and Behl, Johannes and Cachin, Christian and Distler, Tobias and Kuhnle, Simon and Mohammadi, Seyed Vahid and Schr{\"o}der-Preikschat, Wolfgang and Stengel, Klaus},
  booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={295--308},
  year={2012},
  organization={ACM}
}

@inproceedings{chun2007attested,
  title={Attested append-only memory: Making adversaries stick to their word},
  author={Chun, Byung-Gon and Maniatis, Petros and Shenker, Scott and Kubiatowicz, John},
  booktitle={Operating Systems Review (OSR)},
  volume={41-6},
  pages={189--204},
  year={2007},
  organization={ACM SIGOPS}
}

@inproceedings{li2007beyond,
  title={Beyond One-Third Faulty Replicas in Byzantine Fault Tolerant Systems.},
  author={Li, Jinyuan and Mazi{\'e}res, David},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  year={2007},
  organization={USENIX Association}
}

@article{amir2011prime,
  title={Prime: Byzantine replication under attack},
  author={Amir, Yair and Coan, Brian and Kirsch, Jonathan and Lane, John},
  journal={Transactions on Dependable and Secure Computing},
  volume={8},
  number={4},
  pages={564--577},
  year={2011},
  publisher={IEEE}
}

@inproceedings{veronese2009spin,
  title={Spin one's wheels? Byzantine fault tolerance with a spinning primary},
  author={Veronese, Giuliana Santos and Correia, Miguel and Bessani, Alysson Neves and Lung, Lau Cheuk},
  booktitle={Int. Symposium on Reliable Distributed Systems (SRDS)},
  pages={135--144},
  year={2009},
  organization={IEEE}
}

@inproceedings{aublin2013rbft,
  title={Rbft: Redundant byzantine fault tolerance},
  author={Aublin, Pierre-Louis and Mokhtar, Sonia Ben and Qu{\'e}ma, Vivien},
  booktitle={Int. Conf. on Distributed Computing Systems (ICDCS)},
  pages={297--306},
  year={2013},
  organization={IEEE}
}

@inproceedings{porto2015visigoth,
  title={Visigoth fault tolerance},
  author={Porto, Daniel and Leit{\~a}o, Jo{\~a}o and Li, Cheng and Clement, Allen and Kate, Aniket and Junqueira, Flavio and Rodrigues, Rodrigo},
  booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={8},
  year={2015},
  organization={ACM}
}

@inproceedings{serafini2010scrooge,
  title={Scrooge: Reducing the costs of fast Byzantine replication in presence of unresponsive replicas},
  author={Serafini, Marco and Bokor, P{\'e}ter and Dobre, Dan and Majuntke, Matthias and Suri, Neeraj},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={353--362},
  year={2010},
  organization={IEEE}
}

@article{abd2005fault,
  title={Fault-scalable Byzantine fault-tolerant services},
  author={Abd-El-Malek, Michael and Ganger, Gregory R and Goodson, Garth R and Reiter, Michael K and Wylie, Jay J},
  journal={Operating Systems Review (OSR)},
  volume={39},
  number={5},
  pages={59--74},
  year={2005},
  publisher={ACM SIGOPS}
}

@inproceedings{song2008bosco,
  title={Bosco: One-step byzantine asynchronous consensus},
  author={Song, Yee Jiun and van Renesse, Robbert},
  booktitle={Int. Symposium on Distributed Computing (DISC)},
  pages={438--450},
  year={2008},
  organization={Springer}
}

@article{distler2016resource,
  title={Resource-efficient Byzantine fault tolerance},
  author={Distler, Tobias and Cachin, Christian and Kapitza, R{\"u}diger},
  journal={Transactions on Computers},
  volume={65},
  number={9},
  pages={2807--2819},
  year={2016},
  publisher={IEEE}
}

@inproceedings{distler2011spare,
  title={SPARE: Replicas on Hold},
  author={Distler, Tobias and Popov, Ivan and Schr{\"o}der-Preikschat, Wolfgang and Reiser, Hans P and Kapitza, R{\"u}diger},
  booktitle={Network and Distributed System Security Symposium (NDSS)},
  year={2011}
}

@inproceedings{wood2011zz,
  title={ZZ and the art of practical BFT execution},
  author={Wood, Timothy and Singh, Rahul and Venkataramani, Arun and Shenoy, Prashant and Cecchet, Emmanuel},
  booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={123--138},
  year={2011},
  organization={ACM}
}

@inproceedings{veronese2010ebawa,
  title={EBAWA: Efficient Byzantine agreement for wide-area networks},
  author={Veronese, Giuliana Santos and Correia, Miguel and Bessani, Alysson Neves and Lung, Lau Cheuk},
  booktitle={Int. Symposium on High Assurance Systems Engineering (HASE)},
  pages={10--19},
  year={2010},
  organization={IEEE}
}

@article{correia2013bft,
  title={Bft-to: Intrusion tolerance with less replicas},
  author={Correia, Miguel and Neves, Nuno Ferreira and Verissimo, Paulo},
  journal={The Computer Journal},
  volume={56},
  number={6},
  pages={693--715},
  year={2013},
  publisher={Oxford University Press}
}

@article{kieckhafer1994reaching,
  title={Reaching approximate agreement with mixed-mode faults},
  author={Kieckhafer, Roger M. and Azadmanesh, Mohammad H.},
  journal={Transactions on Parallel and Distributed Systems},
  volume={5},
  number={1},
  pages={53--63},
  year={1994},
  publisher={IEEE}
}


@inproceedings{gai2021dissecting,
  title={Dissecting the Performance of Chained-BFT},
  author={Gai, Fangyu and Farahbakhsh, Ali and Niu, Jianyu and Feng, Chen and Beschastnikh, Ivan and Duan, Hao},
  booktitle={Int. Conf. on Distributed Computing Systems (ICDCS)},
  pages={595-606},
  year={2021},
  organization={IEEE}
}

@inproceedings{bessani2014state,
  title={State machine replication for the masses with BFT-SMART},
  author={Bessani, Alysson and Sousa, Joao and Alchieri, Eduardo EP},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={355--362},
  year={2014},
  organization={IEEE}
}

@inproceedings{borran2010leader,
  title={A leader-free byzantine consensus algorithm},
  author={Borran, Fatemeh and Schiper, Andr{\'e}},
  booktitle={Int. Conf. on Distributed Computing and Networking (ICDCN)},
  pages={67--78},
  year={2010},
  organization={Springer}
}

@article{abraham2018revisiting,
  title={Revisiting fast practical byzantine fault tolerance: Thelma, velma, and zelma},
  author={Abraham, Ittai and Gueta, Guy and Malkhi, Dahlia and Martin, Jean-Philippe},
  journal={arXiv preprint arXiv:1801.10022},
  year={2018}
}

@article{aublin2015next,
  title={The next 700 BFT protocols},
  author={Aublin, Pierre-Louis and Guerraoui, Rachid and Kne{\v{z}}evi{\'c}, Nikola and Qu{\'e}ma, Vivien and Vukoli{\'c}, Marko},
  journal={Transactions on Computer Systems (TOCS)},
  volume={32},
  number={4},
  pages={12},
  year={2015},
  publisher={ACM}
}

@inproceedings{guerraoui2010next,
  title={The next 700 BFT protocols},
  author={Guerraoui, Rachid and Kne{\v{z}}evi{\'c}, Nikola and Qu{\'e}ma, Vivien and Vukoli{\'c}, Marko},
  booktitle={European conf. on Computer systems (EuroSys)},
  pages={363--376},
  year={2010},
  organization={ACM}
}

@article{ailijiang2019wpaxos,
  title={WPaxos: Wide area network flexible consensus},
  author={Ailijiang, Ailidani and Charapko, Aleksey and Demirbas, Murat and Kosar, Tevfik},
  journal={IEEE Transactions on Parallel and Distributed Systems},
  volume={31},
  number={1},
  pages={211--223},
  year={2019},
  publisher={IEEE}
}

@inproceedings{howard2017flexible,
  title={Flexible Paxos: Quorum Intersection Revisited},
  author={Howard, Heidi and Malkhi, Dahlia and Spiegelman, Alexander},
  booktitle={Int. Conf. on Principles of Distributed Systems (OPODIS)},
  year={2017}
}

@article{abraham2021optimal,
  title={Optimal Good-case Latency for Rotating Leader Synchronous BFT},
  author={Abraham, Ittai and Nayak, Kartik and Shrestha, Nibesh},
  journal={Cryptology ePrint Archive},
  year={2021}
}

@inproceedings{suri2021basil,
  title={Basil: Breaking up BFT with ACID (transactions)},
  author={Suri-Payer, Florian and Burke, Matthew and Wang, Zheng and Zhang, Yunhao and Alvisi, Lorenzo and Crooks, Natacha},
  booktitle={ACM SIGOPS Symposium on Operating Systems Principles (SOSP)},
  pages={1--17},
  year={2021},
  organization={ACM}
}

@inproceedings{lee2020replicated,
  title={Replicated state machines without replicated execution},
  author={Lee, Jonathan and Nikitin, Kirill and Setty, Srinath},
  booktitle={Symposium on Security and Privacy (SP)},
  pages={119--134},
  year={2020},
  organization={IEEE}
}

@inproceedings{kelkar2020order,
  title={Order-fairness for byzantine consensus},
  author={Kelkar, Mahimna and Zhang, Fan and Goldfeder, Steven and Juels, Ari},
  booktitle={Annual Int. Cryptology Conf.},
  pages={451--480},
  year={2020},
  organization={Springer}
}

@inproceedings{asayag2018fair,
  title={A fair consensus protocol for transaction ordering},
  author={Asayag, Avi and Cohen, Gad and Grayevsky, Ido and Leshkowitz, Maya and Rottenstreich, Ori and Tamari, Ronen and Yakira, David},
  booktitle={Int. Conf. on Network Protocols (ICNP)},
  pages={55--65},
  year={2018},
  organization={IEEE}
}

@article{baird2016swirlds,
  title={The swirlds hashgraph consensus algorithm: Fair, fast, byzantine fault tolerance},
  author={Baird, Leemon},
  journal={Swirlds Tech Reports SWIRLDS-TR-2016-01, Tech. Rep},
  year={2016}
}

@inproceedings{cachin2001secure,
  title={Secure and efficient asynchronous broadcast protocols},
  author={Cachin, Christian and Kursawe, Klaus and Petzold, Frank and Shoup, Victor},
  booktitle={Annual Int. Cryptology Conf.},
  pages={524--541},
  year={2001},
  organization={Springer}
}

@inproceedings{miller2016honey,
  title={The honey badger of BFT protocols},
  author={Miller, Andrew and Xia, Yu and Croman, Kyle and Shi, Elaine and Song, Dawn},
  booktitle={Conf. on Computer and Communications Security (CCS)},
  pages={31--42},
  year={2016},
  organization={ACM}
}

@article{buterin2020combining,
  title={Combining GHOST and casper},
  author={Buterin, Vitalik and Hernandez, Diego and Kamphefner, Thor and Pham, Khiem and Qiao, Zhi and Ryan, Danny and Sin, Juhyeok and Wang, Ying and Zhang, Yan X},
  journal={arXiv preprint arXiv:2003.03052},
  year={2020}
}

@inproceedings{stathakopoulou2021adding,
  title={Adding Fairness to Order: Preventing Front-Running Attacks in BFT Protocols using TEEs},
  author={Stathakopoulou, Chrysoula and R{\"u}sch, Signe and Brandenburger, Marcus and Vukoli{\'c}, Marko},
  booktitle={Int. Symp on Reliable Distributed Systems (SRDS)},
  pages={34--45},
  year={2021},
  organization={IEEE}
}

@inproceedings{kelkar2023themis,
  title={Themis: Fast, strong order-fairness in byzantine consensus},
  author={Kelkar, Mahimna and Deb, Soubhik and Long, Sishan and Juels, Ari and Kannan, Sreeram},
  booktitle={SIGSAC Conf. on Computer and Communications Security (CCS)},
  pages={475--489},
  year={2023},
  organization={ACM}
}

@inproceedings{neiheiser2021kauri,
  title={Kauri: Scalable BFT Consensus with Pipelined Tree-Based Dissemination and Aggregation},
  author={Neiheiser, Ray and Matos, Miguel and Rodrigues, Lu{\'\i}s},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={35--48},
  year={2021},
  organization={ACM}
}

@inproceedings{shrestha2020optimality,
  title={On the optimality of optimistic responsiveness},
  author={Shrestha, Nibesh and Abraham, Ittai and Ren, Ling and Nayak, Kartik},
  booktitle={Conf. on Computer and Communications Security (CCS)},
  pages={839--857},
  year={2020},
  organization={ACM}
}

@inproceedings{zhang2020byzantine,
  title={Byzantine ordered consensus without Byzantine oligarchy},
  author={Zhang, Yunhao and Setty, Srinath and Chen, Qi and Zhou, Lidong and Alvisi, Lorenzo},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={633--649},
  year={2020},
  organization={USENIX Association}
}

@inproceedings{neiheiser2018fireplug,
  title={Fireplug: Flexible and robust n-version geo-replication of graph databases},
  author={Neiheiser, Ray and Presser, Daniel and Rech, Luciana and Bravo, Manuel and Rodrigues, Lu{\'\i}s and Correia, Miguel},
  booktitle={Int. Conf. on Information Networking (ICOIN)},
  pages={110--115},
  year={2018},
  organization={IEEE}
}

@inproceedings{moraru2012egalitarian,
  title={Egalitarian paxos},
  author={Moraru, Iulian and Andersen, David G and Kaminsky, Michael},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  year={2012},
  organization={ACM}
}

@inproceedings{arun2019ezbft,
  title={ezbft: Decentralizing byzantine fault-tolerant state machine replication},
  author={Arun, Balaji and Peluso, Sebastiano and Ravindran, Binoy},
  booktitle={Int. Conf. on Distributed Computing Systems (ICDCS)},
  pages={565--577},
  year={2019},
  organization={IEEE}
}

@article{voron2019dispel,
  title={Dispel: Byzantine SMR with distributed pipelining},
  author={Voron, Gauthier and Gramoli, Vincent},
  journal={arXiv preprint arXiv:1912.10367},
  year={2019}
}

@inproceedings{biely2012s,
  title={S-paxos: Offloading the leader for high throughput state machine replication},
  author={Biely, Martin and Milosevic, Zarko and Santos, Nuno and Schiper, Andre},
  booktitle={Symposium on Reliable Distributed Systems (SRDS)},
  pages={111--120},
  year={2012},
  organization={IEEE}
}

@article{stathakopoulou2022solution,
  title={[Solution] Mir-BFT: Scalable and Robust BFT for Decentralized Networks},
  author={Stathakopoulou, Chrysoula and Tudor, David and Pavlovic, Matej and Vukoli{\'c}, Marko},
  journal={Journal of Systems Research},
  volume={2},
  number={1},
  year={2022}
}


@inproceedings{gupta2021rcc,
  title={Rcc: Resilient concurrent consensus for high-throughput secure transaction processing},
  author={Gupta, Suyash and Hellings, Jelle and Sadoghi, Mohammad},
  booktitle={Int. Conf. on Data Engineering (ICDE)},
  pages={1392--1403},
  year={2021},
  organization={IEEE}
}

@inproceedings{charapko2021pigpaxos,
  title={PigPaxos: Devouring the communication bottlenecks in distributed consensus},
  author={Charapko, Aleksey and Ailijiang, Ailidani and Demirbas, Murat},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={235--247},
  year={2021},
  organization={ACM}
}

@inproceedings{moraru2013there,
  title={There is more consensus in egalitarian parliaments},
  author={Moraru, Iulian and Andersen, David G and Kaminsky, Michael},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={358--372},
  year={2013},
  organization={ACM}
}

@inproceedings{ailijiang2019dissecting,
  title={Dissecting the performance of strongly-consistent replication protocols},
  author={Ailijiang, Ailidani and Charapko, Aleksey and Demirbas, Murat},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={1696--1710},
  year={2019},
  organization={ACM}
}

@article{whittaker2021scaling,
  title={Scaling replicated state machines with compartmentalization},
  author={Whittaker, Michael and Ailijiang, Ailidani and Charapko, Aleksey and Demirbas, Murat and Giridharan, Neil and Hellerstein, Joseph M and Howard, Heidi and Stoica, Ion and Szekeres, Adriana},
  journal={Proceedings of the VLDB Endowment},
  volume={14},
  number={11},
  pages={2203--2215},
  year={2021},
  publisher={VLDB Endowment}
}

@inproceedings{alqahtani2021bigbft,
  title={BigBFT: A Multileader Byzantine Fault Tolerance Protocol for High Throughput},
  author={Alqahtani, Salem and Demirbas, Murat},
  booktitle={Int. Performance Computing and Communications Conf. (IPCCC)},
  pages={1--10},
  year={2021},
  organization={IEEE}
}

@inproceedings{dobre2010hp,
  title={HP: Hybrid paxos for WANs},
  author={Dobre, Dan and Majuntke, Matthias and Serafini, Marco and Suri, Neeraj},
  booktitle={European Dependable Computing Conf. (EDCC)},
  pages={117--126},
  year={2010},
  organization={IEEE}
}

@inproceedings{aguilera2021frugal,
  title={Frugal Byzantine Computing},
  author={Aguilera, Marcos K and Ben-David, Naama and Guerraoui, Rachid and Papuc, Dalia and Xygkis, Athanasios and Zablotchi, Igor},
  booktitle={Int. Symposium on Distributed Computing (DISC)},
  year={2021}
}

@inproceedings{aguilera2018passing,
  title={Passing messages while sharing memory},
  author={Aguilera, Marcos K and Ben-David, Naama and Calciu, Irina and Guerraoui, Rachid and Petrank, Erez and Toueg, Sam},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={51--60},
  year={2018},
  organization={ACM}
}

@inproceedings{aguilera2019impact,
  title={The impact of RDMA on agreement},
  author={Aguilera, Marcos K and Ben-David, Naama and Guerraoui, Rachid and Marathe, Virendra and Zablotchi, Igor},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={409--418},
  year={2019}
}

@inproceedings{abraham2020brief,
  title={Brief Announcement: Byzantine Agreement, Broadcast and State Machine Replication with Optimal Good-Case Latency},
  author={Abraham, Ittai and Nayak, Kartik and Ren, Ling and Xiang, Zhuolun},
  booktitle={Int. Symposium on Distributed Computing (DISC)},
  year={2020},
  organization={Schloss Dagstuhl-Leibniz-Zentrum f{\"u}r Informatik}
}

@inproceedings{yadav2023flexiraft,
  title={FlexiRaft: Flexible Quorums with Raft.},
  author={Yadav, Ritwik and Rahut, Anirban},
  booktitle={CIDR},
  year={2023}
}

%%%%DB

@inproceedings{bernstein2011hyder,
  title={Hyder-A Transactional Record Manager for Shared Flash.},
  author={Bernstein, Philip A and Reid, Colin W and Das, Sudipto},
  booktitle={Conf. on Innovative Data Systems Research (CIDR)},
  pages={9--20},
  year={2011}
}

@article{faleiro2015rethinking,
  title={Rethinking serializable multiversion concurrency control},
  author={Faleiro, Jose M and Abadi, Daniel J},
  journal={Proceedings of the VLDB Endowment},
  volume={8},
  number={11},
  pages={1190-1201},
  year={2015},
  publisher={VLDB Endowment}
}


@inproceedings{hellings2019brief,
  title={Brief Announcement: The Fault-Tolerant Cluster-Sending Problem},
  author={Hellings, Jelle and Sadoghi, Mohammad},
  booktitle={Int. Symposium on Distributed Computing (DISC)},
  pages={44},
  year={2019}
}

@inproceedings{lamport2011brief,
  title={Brief Announcement: Leaderless Byzantine Paxos},
  author={Leslie Lamport},
  booktitle={Int. Symposium on Distributed Computing (DISC)},
  pages={141-142},
  year={2011}
}

@inproceedings{bano2022twins,
  title={Twins: Bft systems made robust},
  author={Bano, Shehar and Sonnino, Alberto and Chursin, Andrey and Perelman, Dmitri and Li, Zekun and Ching, Avery and Malkhi, Dahlia},
  booktitle={Int. Conf. on Principles of Distributed Systems (OPODIS)},
  year={2022},
  organization={Schloss Dagstuhl-Leibniz-Zentrum f{\"u}r Informatik}
}

@article{wang2024bftdiagnosis,
  title={BFTDiagnosis: An automated security testing framework with malicious behavior injection for BFT protocols},
  author={Wang, Jitao and Zhang, Bo and Wang, Kai and Wang, Yuzhou and Han, Weili},
  journal={Computer Networks},
  volume={249},
  pages={110404},
  year={2024},
  publisher={Elsevier}
}

@inproceedings{crain2018dbft,
  title={DBFT: Efficient leaderless Byzantine consensus and its application to blockchains},
  author={Crain, Tyler and Gramoli, Vincent and Larrea, Mikel and Raynal, Michel},
  booktitle={Int. Symposium on Network Computing and Applications (NCA)},
  pages={1--8},
  year={2018},
  organization={IEEE}
}

@inproceedings{duan2018beat,
  title={BEAT: Asynchronous BFT made practical},
  author={Duan, Sisi and Reiter, Michael K and Zhang, Haibin},
  booktitle={Conf. on Computer and Communications Security (CCS)},
  pages={2028--2041},
  year={2018},
  organization={ACM}
}

@inproceedings{singh2008bft,
  title={BFT Protocols Under Fire.},
  author={Singh, Atul and Das, Tathagata and Maniatis, Petros and Druschel, Peter and Roscoe, Timothy},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  volume={8},
  pages={189--204},
  year={2008},
  organization={USENIX Association}
}

@inproceedings{ramasamy2005parsimonious,
  title={Parsimonious asynchronous byzantine-fault-tolerant atomic broadcast},
  author={Ramasamy, HariGovind V and Cachin, Christian},
  booktitle={Int. Conf. On Principles Of Distributed Systems (OPODIS)},
  pages={88--102},
  year={2005},
  organization={Springer}
}

@inproceedings{junqueira2011zab,
  title={Zab: High-performance broadcast for primary-backup systems},
  author={Junqueira, Flavio P and Reed, Benjamin C and Serafini, Marco},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={245--256},
  year={2011},
  organization={IEEE}
}

@inproceedings{li2007paxos,
  title={The paxos register},
  author={Li, Harry C and Clement, Allen and Aiyer, Amitanand S and Alvisi, Lorenzo},
  booktitle={IEEE Int. Symposium on Reliable Distributed Systems (SRDS)},
  pages={114--126},
  year={2007},
  organization={IEEE}
}

@inproceedings{lampson2001abcd,
  title={The ABCD's of Paxos},
  author={Lampson, Butler},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  volume={1},
  pages={13},
  year={2001}
}

@article{lamport2005generalized,
  title={Generalized consensus and Paxos},
  author={Lamport, Leslie},
  year={2005},
  publisher={Citeseer}
}

@incollection{lamport2019part,
  title={The part-time parliament},
  author={Lamport, Leslie},
  booktitle={Concurrency: the Works of Leslie Lamport},
  pages={277--317},
  year={2019}
}

@inproceedings{chandra2007paxos,
  title={Paxos made live: an engineering perspective},
  author={Chandra, Tushar D and Griesemer, Robert and Redstone, Joshua},
  booktitle={symposium on Principles of Distributed Computing (PODC)},
  pages={398--407},
  year={2007},
  organization={ACM}
}

@inproceedings{ben1983another,
  title={Another Advantage of Free Choice: Completely Asynchronous Agreement Protocols (Extended Abstract).},
  author={Ben-Or, Michael},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={27--30},
  year={1983},
  organization={ACM}
}

@article{amir2008steward,
  title={Steward: Scaling Byzantine fault-tolerant replication to wide area networks},
  author={Amir, Yair and Danilov, Claudiu and Dolev, Danny and Kirsch, Jonathan and Lane, John and Nita-Rotaru, Cristina and Olsen, Josh and Zage, David},
  journal={IEEE Transactions on Dependable and Secure Computing},
  volume={7},
  number={1},
  pages={80--93},
  year={2008},
  publisher={IEEE}
}

@inproceedings{abraham2021good,
  title={Good-case Latency of Byzantine Broadcast: a Complete Categorization},
  author={Abraham, Ittai and Nayak, Kartik and Ren, Ling and Xiang, Zhuolun},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={331--341},
  year={2021},
  organization={ACM}
}

@inproceedings{abraham2022good,
  title={Good-Case and Bad-Case Latency of Unauthenticated Byzantine Broadcast: A Complete Categorization},
  author={Abraham, Ittai and Ren, Ling and Xiang, Zhuolun},
  booktitle={Int. Conf. on Principles of Distributed Systems (OPODIS)},
  year={2022}
}

@article{attiya1994bounds,
  title={Bounds on the time to reach agreement in the presence of timing uncertainty},
  author={Attiya, Hagit and Dwork, Cynthia and Lynch, Nancy and Stockmeyer, Larry},
  journal={Journal of the ACM (JACM)},
  volume={41},
  number={1},
  pages={122--152},
  year={1994},
  publisher={ACM}
}

@article{alonso1995partitioned,
  title={Partitioned data objects in distributed databases},
  author={Alonso, Gustavo and El Abbadi, Amr},
  journal={Distributed and Parallel Databases},
  volume={3},
  number={1},
  pages={5--35},
  year={1995},
  publisher={Springer}
}

@inproceedings{barbard1992demarcation,
  title={The Demarcation Protocol: A technique for maintaining linear arithmetic constraints in distributed database systems},
  author={Barbard, Daniel and Garcia-Molina, Hector},
  booktitle={Int. Conf. on Extending Database Technology (EDBT)},
  pages={373--388},
  year={1992},
  organization={Springer}
}

@inproceedings{maiyya2021samya,
  title={Samya: A Geo-Distributed Data System for High Contention Aggregate Data},
  author={Maiyya, Sujaya and Ahmad, Ishtiyaque and Agrawal, Divyakant and El Abbadi, Amr},
  booktitle={Int. Conf. on Data Engineering (ICDE)},
  pages={1440--1451},
  year={2021},
  organization={IEEE}
}

@inproceedings{angel2018pir,
  title={PIR with compressed queries and amortized query processing},
  author={Angel, Sebastian and Chen, Hao and Laine, Kim and Setty, Srinath},
  booktitle={symposium on security and privacy (SP)},
  pages={962--979},
  year={2018},
  organization={IEEE}
}

@inproceedings{ahmad2021addra,
  title={Addra: Metadata-private voice communication over fully untrusted infrastructure},
  author={Ahmad, Ishtiyaque and Yang, Yuntian and Agrawal, Divyakant and El Abbadi, Amr and Gupta, Trinabh},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  year={2021},
  organization={USENIX Association}
}

@article{melchor2016xpir,
  title={XPIR: Private information retrieval for everyone},
  author={Melchor, Carlos Aguilar and Barrier, Joris and Fousse, Laurent and Killijian, Marc-Olivier},
  journal={Proceedings on Privacy Enhancing Technologies},
  volume={2016},
  pages={155--174},
  year={2016}
}

@article{correia2011byzantine,
  title={Byzantine consensus in asynchronous message-passing systems: a survey},
  author={Correia, Miguel and Veronese, Giuliana Santos and Neves, Nuno Ferreira and Verissimo, Paulo},
  journal={Int. Journal of Critical Computer-Based Systems},
  volume={2},
  number={2},
  pages={141--161},
  year={2011},
  publisher={Inderscience Publishers}
}

@inproceedings{bracha1984asynchronous,
  title={An asynchronous [(n-1)/3]-resilient consensus protocol},
  author={Bracha, Gabriel},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={154--162},
  year={1984},
  organization={ACM}
}

@article{correia2006consensus,
  title={From consensus to atomic broadcast: Time-free Byzantine-resistant protocols without signatures},
  author={Correia, Miguel and Neves, Nuno Ferreira and Ver{\'\i}ssimo, Paulo},
  journal={The Computer Journal},
  volume={49},
  number={1},
  pages={82--96},
  year={2006},
  publisher={OUP}
}

@article{dolev1987minimal,
  title={On the minimal synchronism needed for distributed consensus},
  author={Dolev, Danny and Dwork, Cynthia and Stockmeyer, Larry},
  journal={Journal of the ACM (JACM)},
  volume={34},
  number={1},
  pages={77--97},
  year={1987},
  publisher={ACM}
}

@inproceedings{rabin1983randomized,
  title={Randomized byzantine generals},
  author={Rabin, Michael O},
  booktitle={Symposium on Foundations of Computer Science (SFCS)},
  pages={403--409},
  year={1983},
  organization={IEEE}
}

@article{chandra1996unreliable,
  title={Unreliable failure detectors for reliable distributed systems},
  author={Chandra, Tushar Deepak and Toueg, Sam},
  journal={Journal of the ACM (JACM)},
  volume={43},
  number={2},
  pages={225--267},
  year={1996},
  publisher={ACM}
}

@inproceedings{malkhi1997unreliable,
  title={Unreliable intrusion detection in distributed computations},
  author={Malkhi, Dahlia and Reiter, Michael},
  booktitle={Computer Security Foundations Workshop},
  pages={116--124},
  year={1997},
  organization={IEEE}
}

@article{correia2005low,
  title={Low complexity Byzantine-resilient consensus},
  author={Correia, Miguel and Neves, Nuno Ferreira and Lung, Lau Cheuk and Ver{\'\i}ssimo, Paulo},
  journal={Distributed Computing},
  volume={17},
  number={3},
  pages={237--249},
  year={2005},
  publisher={Springer}
}

@article{neves2005solving,
  title={Solving vector consensus with a wormhole},
  author={Neves, Nuno Ferreira and Correia, Miguel and Verissimo, Paulo},
  journal={IEEE Transactions on Parallel and Distributed Systems},
  volume={16},
  number={12},
  pages={1120--1131},
  year={2005},
  publisher={IEEE}
}

@article{bessani2008crutial,
  title={The CRUTIAL way of critical infrastructure protection},
  author={Bessani, Alysson Neves and Sousa, Paulo and Correia, Miguel and Neves, Nuno Ferreira and Verissimo, Paulo},
  journal={IEEE Security \& Privacy},
  volume={6},
  number={6},
  pages={44--51},
  year={2008},
  publisher={IEEE}
}

@article{garcia2016sieveq,
  title={SieveQ: A layered bft protection system for critical services},
  author={Garcia, Miguel and Neves, Nuno and Bessani, Alysson},
  journal={IEEE Transactions on Dependable and Secure Computing},
  volume={15},
  number={3},
  pages={511--525},
  year={2016},
  publisher={IEEE}
}

@inproceedings{babay2019deploying,
  title={Deploying intrusion-tolerant SCADA for the power grid},
  author={Babay, Amy and Schultz, John and Tantillo, Thomas and Beckley, Samuel and Jordan, Eamon and Ruddell, Kevin and Jordan, Kevin and Amir, Yair},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={328--335},
  year={2019},
  organization={IEEE}
}

@inproceedings{nogueira2018challenges,
  title={On the challenges of building a BFT SCADA},
  author={Nogueira, Andr{\'e} and Garcia, Miguel and Bessani, Alysson and Neves, Nuno},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={163--170},
  year={2018},
  organization={IEEE}
}

@inproceedings{berger2018scaling,
  title={Scaling byzantine consensus: A broad analysis},
  author={Berger, Christian and Reiser, Hans P},
  booktitle={Workshop on Scalable and Resilient Infrastructures for Distributed Ledgers},
  pages={13--18},
  year={2018}
}

@article{platania2016choosing,
  title={On choosing server-or client-side solutions for BFT},
  author={Platania, Marco and Obenshain, Daniel and Tantillo, Thomas and Amir, Yair and Suri, Neeraj},
  journal={ACM Computing Surveys (CSUR)},
  volume={48},
  number={4},
  pages={1--30},
  year={2016},
  publisher={ACM}
}

@article{distler2021byzantine,
  title={Byzantine fault-tolerant state-machine replication from a systems perspective},
  author={Distler, Tobias},
  journal={ACM Computing Surveys (CSUR)},
  volume={54},
  number={1},
  pages={1--38},
  year={2021},
  publisher={ACM}
}

@inproceedings{adya2002farsite,
  title={${FARSITE}$: Federated, Available, and Reliable Storage for an Incompletely Trusted Environment},
  author={Adya, Atul and Bolosky, William J and Castro, Miguel and Cermak, Gerald and Chaiken, Ronnie and Douceur, John R and Howell, Jon and Lorch, Jacob R and Theimer, Marvin and Wattenhofer, Roger P},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  year={2002},
 organization={USENIX Association}
}

@misc{zhou2002secure,
  title={Secure distributed on-line certification authority},
  author={Zhou, Lidong and Schneider, Fred and VanRenesse, Robbert and Haas, Zygmunt},
  year={2002},
  month=aug # "~22",
  publisher={Google Patents},
  note={US Patent App. 10/001,588}
}

@article{kirsch2013survivable,
  title={Survivable SCADA via intrusion-tolerant replication},
  author={Kirsch, Jonathan and Goose, Stuart and Amir, Yair and Wei, Dong and Skare, Paul},
  journal={IEEE Transactions on Smart Grid},
  volume={5},
  number={1},
  pages={60--70},
  year={2013},
  publisher={IEEE}
}

@article{sousa2009highly,
  title={Highly available intrusion-tolerant services with proactive-reactive recovery},
  author={Sousa, Paulo and Bessani, Alysson Neves and Correia, Miguel and Neves, Nuno Ferreira and Verissimo, Paulo},
  journal={IEEE Transactions on Parallel and Distributed Systems},
  volume={21},
  number={4},
  pages={452--465},
  year={2009},
  publisher={IEEE}
}

@article{roeder2010proactive,
  title={Proactive obfuscation},
  author={Roeder, Tom and Schneider, Fred B},
  journal={ACM Transactions on Computer Systems (TOCS)},
  volume={28},
  number={2},
  pages={1--54},
  year={2010},
  publisher={ACM}
}

@inproceedings{garcia2013intrusion,
  title={An intrusion-tolerant firewall design for protecting SIEM systems},
  author={Garcia, Miguel and Neves, Nuno and Bessani, Alysson},
  booktitle={Conf. on Dependable Systems and Networks Workshop (DSN-W)},
  pages={1--7},
  year={2013},
  organization={IEEE}
}

@inproceedings{malkhi1998secure,
  title={Secure and scalable replication in Phalanx},
  author={Malkhi, Dahlia and Reiter, Michael K},
  booktitle={Symposium on Reliable Distributed Systems (SRDS)},
  pages={51--58},
  year={1998},
  organization={IEEE}
}

@article{zhou2002coca,
  title={COCA: A secure distributed online certification authority},
  author={Zhou, Lidong and Schneider, Fred B and Van Renesse, Robbert},
  journal={ACM Transactions on Computer Systems (TOCS)},
  volume={20},
  number={4},
  pages={329--368},
  year={2002},
  publisher={ACM}
}

@article{hendricks2007low,
  title={Low-overhead byzantine fault-tolerant storage},
  author={Hendricks, James and Ganger, Gregory R and Reiter, Michael K},
  journal={ACM SIGOPS Operating Systems Review},
  volume={41},
  number={6},
  pages={73--86},
  year={2007},
  publisher={ACM}
}

@inproceedings{dobre2013powerstore,
  title={PoWerStore: Proofs of writing for efficient and robust storage},
  author={Dobre, Dan and Karame, Ghassan and Li, Wenting and Majuntke, Matthias and Suri, Neeraj and Vukoli{\'c}, Marko},
  booktitle={Conf. on Computer and communications security (CCS)},
  pages={285--298},
  year={2013},
  organization={ACM}
}

@inproceedings{goodson2004efficient,
  title={Efficient Byzantine-tolerant erasure-coded storage},
  author={Goodson, Garth R and Wylie, Jay J and Ganger, Gregory R and Reiter, Michael K},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={135--144},
  year={2004},
  organization={IEEE}
}

@inproceedings{bravenboer2009strictly,
  title={Strictly declarative specification of sophisticated points-to analyses},
  author={Bravenboer, Martin and Smaragdakis, Yannis},
  booktitle={ Conf. on Object-oriented programming systems languages and applications},
  pages={243--262},
  year={2009},
  organization={ACM}
}

@inproceedings{whaley2004cloning,
  title={Cloning-based context-sensitive pointer alias analysis using binary decision diagrams},
  author={Whaley, John and Lam, Monica S},
  booktitle={Conf. on Programming language design and implementation (PLDI)},
  pages={131--144},
  year={2004},
  organization={ACM}
}

@inproceedings{flores2020datalog,
  title={Datalog disassembly},
  author={Flores-Montoya, Antonio and Schulte, Eric},
  booktitle={Security Symposium},
  pages={1075--1092},
  year={2020},
  organization={USENIX Association}
}

@inproceedings{guarnieri2009gatekeeper,
  title={GATEKEEPER: Mostly Static Enforcement of Security and Reliability Policies for JavaScript Code.},
  author={Guarnieri, Salvatore and Livshits, V Benjamin},
  booktitle={Security Symposium},
  volume={10},
  pages={78--85},
  year={2009},
  organization={USENIX Association}
}

@inproceedings{jordan2016souffle,
  title={Souffl{\'e}: On synthesis of program analyzers},
  author={Jordan, Herbert and Scholz, Bernhard and Suboti{\'c}, Pavle},
  booktitle={Int. Conf. on Computer Aided Verification (CAV)},
  pages={422--430},
  year={2016},
  organization={Springer}
}

@inproceedings{livshits2005finding,
  title={Finding Security Vulnerabilities in Java Applications with Static Analysis.},
  author={Livshits, V Benjamin and Lam, Monica S},
  booktitle={Security Symposium},
  volume={14},
  pages={18--18},
  year={2005},
  organization={USENIX Association}
}

@incollection{reps1995demand,
  title={Demand interprocedural program analysis using logic databases},
  author={Reps, Thomas W},
  booktitle={Applications of Logic Databases},
  pages={163--196},
  year={1995},
  publisher={Springer}
}

@inproceedings{scholz2016fast,
  title={On fast large-scale program analysis in datalog},
  author={Scholz, Bernhard and Jordan, Herbert and Suboti{\'c}, Pavle and Westmann, Till},
  booktitle={Int. Conf. on Compiler Construction},
  pages={196--206},
  year={2016}
}

@inproceedings{smaragdakis2010using,
  title={Using Datalog for fast and easy program analysis},
  author={Smaragdakis, Yannis and Bravenboer, Martin},
  booktitle={Int. Datalog 2.0 Workshop},
  pages={245--251},
  year={2010},
  organization={Springer}
}

@inproceedings{whaley2005using,
  title={Using Datalog with binary decision diagrams for program analysis},
  author={Whaley, John and Avots, Dzintars and Carbin, Michael and Lam, Monica S},
  booktitle={Asian Symposium on Programming Languages and Systems},
  pages={97--118},
  year={2005},
  organization={Springer}
}

@article{pedone2001boosting,
  title={Boosting system performance with optimistic distributed protocols},
  author={Pedone, Fernando},
  journal={Computer},
  volume={34},
  number={12},
  pages={80--86},
  year={2001},
  publisher={IEEE}
}

@inproceedings{distler2011increasing,
  title={Increasing performance in Byzantine fault-tolerant systems with on-demand replica consistency},
  author={Distler, Tobias and Kapitza, R{\"u}diger},
  booktitle={European Conf. on Computer systems (EuroSys)},
  pages={91--106},
  year={2011}
}

@inproceedings{kotla2004high,
  title={High throughput Byzantine fault tolerance},
  author={Kotla, Ramakrishna and Dahlin, Michael},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={575--584},
  year={2004},
  organization={IEEE}
}

@inproceedings{li2016sarek,
  title={SAREK: Optimistic parallel ordering in Byzantine fault tolerance},
  author={Li, Bijun and Xu, Wenbo and Abid, Muhammad Zeeshan and Distler, Tobias and Kapitza, R{\"u}diger},
  booktitle={European Dependable Computing Conf. (EDCC)},
  pages={77--88},
  year={2016},
  organization={IEEE}
}

@inproceedings{behl2015consensus,
  title={Consensus-oriented parallelization: How to earn your first million},
  author={Behl, Johannes and Distler, Tobias and Kapitza, R{\"u}diger},
  booktitle={Annual Middleware Conf. (Middleware)},
  pages={173--184},
  year={2015}
}

@article{liu2018scalable,
  title={Scalable byzantine consensus via hardware-assisted secret sharing},
  author={Liu, Jian and Li, Wenting and Karame, Ghassan O and Asokan, N},
  journal={IEEE Transactions on Computers},
  volume={68},
  number={1},
  pages={139--151},
  year={2018},
  publisher={IEEE}
}

@inproceedings{guo2020dumbo,
  title={Dumbo: Faster asynchronous bft protocols},
  author={Guo, Bingyong and Lu, Zhenliang and Tang, Qiang and Xu, Jing and Zhang, Zhenfeng},
  booktitle={Conf. on Computer and Communications Security (CCS)},
  pages={803--818},
  year={2020},
  organization={ACM}
}

@inproceedings{avarikioti2023fnf,
  title={FnF-BFT: A BFT protocol with provable performance under attack},
  author={Avarikioti, Zeta and Heimbach, Lioba and Schmid, Roland and Vanbever, Laurent and Wattenhofer, Roger and Wintermeyer, Patrick},
  booktitle={Int. Colloquium on Structural Information and Communication Complexity (SIROCCO)},
  pages={165--198},
  year={2023},
  organization={Springer}
}

@inproceedings{lu2019honeybadgermpc,
  title={Honeybadgermpc and asynchromix: Practical asynchronous mpc and its application to anonymous communication},
  author={Lu, Donghang and Yurek, Thomas and Kulshreshtha, Samarth and Govind, Rahul and Kate, Aniket and Miller, Andrew},
  booktitle={Conf. on Computer and Communications Security (CCS)},
  pages={887--903},
  year={2019},
  organization={ACM}
}

@inproceedings{levin2009trinc,
  title={TrInc: Small Trusted Hardware for Large Distributed Systems.},
  author={Levin, Dave and Douceur, John R and Lorch, Jacob R and Moscibroda, Thomas},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  volume={9},
  pages={1--14},
  year={2009},
  organization={USENIX Association}
}

@inproceedings{behl2017hybrids,
  title={Hybrids on steroids: SGX-based high performance BFT},
  author={Behl, Johannes and Distler, Tobias and Kapitza, R{\"u}diger},
  booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={222--237},
  year={2017}
}

@inproceedings{mao2009towards,
  title={Towards low latency state machine replication for uncivil wide-area networks},
  author={Mao, Yanhua and Junqueira, Flavio P and Marzullo, Keith},
  booktitle={Workshop on Hot Topics in System Dependability},
  year={2009},
  organization={Citeseer}
}

@inproceedings{renesse2012byzantine,
  title={Byzantine chain replication},
  author={Renesse, Robbert van and Ho, Chi and Schiper, Nicolas},
  booktitle={Int. Conf. On Principles Of Distributed Systems (OPODIS)},
  pages={345--359},
  year={2012},
  organization={Springer}
}

@article{correia2007worm,
  title={Worm-IT--a wormhole-based intrusion-tolerant group communication system},
  author={Correia, Miguel and Neves, Nuno Ferreira and Lung, Lau Cheuk and Ver{\'\i}ssimo, Paulo},
  journal={Journal of Systems and Software},
  volume={80},
  number={2},
  pages={178--197},
  year={2007},
  publisher={Elsevier}
}

@inproceedings{li2018troxy,
  title={Troxy: Transparent access to byzantine fault-tolerant systems},
  author={Li, Bijun and Weichbrodt, Nico and Behl, Johannes and Aublin, Pierre-Louis and Distler, Tobias and Kapitza, R{\"u}diger},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={59--70},
  year={2018},
  organization={IEEE}
}

@inproceedings{milosevic2013bounded,
  title={Bounded delay in Byzantine-tolerant state machine replication},
  author={Milosevic, Zarko and Biely, Martin and Schiper, Andr{\'e}},
  booktitle={Int. Symposium on Reliable Distributed Systems (SRDS)},
  pages={61--70},
  year={2013},
  organization={IEEE}
}

@inproceedings{angel2020disaggregation,
  title={Disaggregation and the Application},
  author={Angel, Sebastian and Nanavati, Mihir and Sen, Siddhartha},
  booktitle={Workshop on Hot Topics in Cloud Computing (HotCloud)},
  year={2020},
  organization={USENIX Association}
}

@inproceedings{carbonari2017tolerating,
  title={Tolerating faults in disaggregated datacenters},
  author={Carbonari, Amanda and Beschasnikh, Ivan},
  booktitle={Workshop on Hot Topics in Networks},
  pages={164--170},
  year={2017},
  organization={ACM}
}

@inproceedings{costa2014rethinking,
  title={Rethinking the network stack for rack-scale computers},
  author={Costa, Paolo and Ballani, Hitesh and Narayanan, Dushyanth},
  booktitle={Workshop on Hot Topics in Cloud Computing (HotCloud)},
  year={2014},
  organization={USENIX Association}
}

@inproceedings{shrivastav2019shoal,
  title={Shoal: A network architecture for disaggregated racks},
  author={Shrivastav, Vishal and Valadarsky, Asaf and Ballani, Hitesh and Costa, Paolo and Lee, Ki Suh and Wang, Han and Agarwal, Rachit and Weatherspoon, Hakim},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  pages={255--270},
  year={2019},
  organization={USENIX Association}
}

@article{zhang2020understanding,
  title={Understanding the effect of data center resource disaggregation on production DBMSs},
  author={Zhang, Qizhen and Cai, Yifan and Chen, Xinyi and Angel, Sebastian and Chen, Ang and Liu, Vincent and Loo, Boon Thau},
  journal={Proceedings of the VLDB Endowment},
  volume={13},
  number={9},
  year={2020}
}

@inproceedings{malkhi1998survivable,
  title={Survivable consensus objects},
  author={Malkhi, Dahlia and Reiter, Michael K},
  booktitle={Symposium on Reliable Distributed Systems (SRDS)},
  pages={271--279},
  year={1998},
  organization={IEEE}
}

@article{malkhi1998byzantine,
  title={Byzantine quorum systems},
  author={Malkhi, Dahlia and Reiter, Michael},
  journal={Distributed computing},
  volume={11},
  number={4},
  pages={203--213},
  year={1998},
  publisher={Springer}
}

@article{cotroneo2014survey,
  title={A survey of software aging and rejuvenation studies},
  author={Cotroneo, Domenico and Natella, Roberto and Pietrantuono, Roberto and Russo, Stefano},
  journal={ACM Journal on Emerging Technologies in Computing Systems (JETC)},
  volume={10},
  number={1},
  pages={1--34},
  year={2014},
  publisher={Acm}
}

@inproceedings{huang1995software,
  title={Software rejuvenation: Analysis, module and applications},
  author={Huang, Yennun and Kintala, Chandra and Kolettis, Nick and Fulton, N Dudley},
  booktitle={Int. Symposium on fault-tolerant computing. Digest of papers},
  pages={381--390},
  year={1995},
  organization={IEEE}
}

@inproceedings{aiyer2005bar,
  title={BAR fault tolerance for cooperative services},
  author={Aiyer, Amitanand S and Alvisi, Lorenzo and Clement, Allen and Dahlin, Mike and Martin, Jean-Philippe and Porth, Carl},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={45--58},
  year={2005},
  organization={ACM}
}

@inproceedings{costan2016sanctum,
  title={Sanctum: Minimal hardware extensions for strong software isolation},
  author={Costan, Victor and Lebedev, Ilia and Devadas, Srinivas},
  booktitle={Security Symposium},
  pages={857--874},
  year={2016},
  organization={USENIX Association}
}

@inproceedings{lee2020keystone,
  title={Keystone: An open framework for architecting trusted execution environments},
  author={Lee, Dayeol and Kohlbrenner, David and Shinde, Shweta and Asanovi{\'c}, Krste and Song, Dawn},
  booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={1--16},
  year={2020}
}

@inproceedings{gupta2023dissecting,
  title={Dissecting BFT consensus: In trusted components we trust!},
  author={Gupta, Suyash and Rahnama, Sajjad and Pandey, Shubham and Crooks, Natacha and Sadoghi, Mohammad},
  booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={521--539},
  year={2023}
}

@inproceedings{habiger2018resource,
  title={Resource-efficient state-machine replication with multithreading and vertical scaling},
  author={Habiger, Gerhard and Hauck, Franz J and K{\"o}stler, Johannes and Reiser, Hans P},
  booktitle={European Dependable Computing Conf. (EDCC)},
  pages={87--94},
  year={2018},
  organization={IEEE}
}

@inproceedings{escobar2019boosting,
  title={Boosting concurrency in parallel state machine replication},
  author={Escobar, Ian Aragon and Alchieri, Eduardo and Dotti, Fernando Lu{\'\i}s and Pedone, Fernando},
  booktitle={Int. Middleware Conf.},
  pages={228--240},
  year={2019}
}

@article{buchman2018latest,
  title={The latest gossip on BFT consensus},
  author={Buchman, Ethan and Kwon, Jae and Milosevic, Zarko},
  journal={arXiv preprint arXiv:1807.04938},
  year={2018}
}

@article{eischer2019scalable,
  title={Scalable Byzantine fault-tolerant state-machine replication on heterogeneous servers},
  author={Eischer, Michael and Distler, Tobias},
  journal={Computing},
  volume={101},
  number={2},
  pages={97--118},
  year={2019},
  publisher={Springer}
}

@article{verissimo2006travelling,
  title={Travelling through wormholes: a new look at distributed systems models},
  author={Ver{\'\i}ssimo, Paulo E},
  journal={ACM SIGACT News},
  volume={37},
  number={1},
  pages={66--81},
  year={2006},
  publisher={ACM}
}

@inproceedings{forrest1997building,
  title={Building diverse computer systems},
  author={Forrest, Stephanie and Somayaji, Anil and Ackley, David H},
  booktitle={Workshop on Hot Topics in Operating Systems},
  pages={67--72},
  year={1997},
  organization={IEEE}
}

@inproceedings{berger2019resilient,
  title={Resilient wide-area Byzantine consensus using adaptive weighted replication},
  author={Berger, Christian and Reiser, Hans P and Sousa, Jo{\~a}o and Bessani, Alysson},
  booktitle={Symposium on Reliable Distributed Systems (SRDS)},
  pages={183--18309},
  year={2019},
  organization={IEEE}
}



@inproceedings{sousa2015separating,
  title={Separating the WHEAT from the chaff: An empirical design for geo-replicated state machines},
  author={Sousa, Jo{\~a}o and Bessani, Alysson},
  booktitle={Symposium on Reliable Distributed Systems (SRDS)},
  pages={146--155},
  year={2015},
  organization={IEEE}
}

@inproceedings{hendricks2010zzyzx,
  title={Zzyzx: Scalable fault tolerance through Byzantine locking},
  author={Hendricks, James and Sinnamohideen, Shafeeq and Ganger, Gregory R and Reiter, Michael K},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={363--372},
  year={2010},
  organization={IEEE}
}

@inproceedings{zhang2021prosecutor,
  title={Prosecutor: an efficient BFT consensus algorithm with behavior-aware penalization against Byzantine attacks},
  author={Zhang, Gengrui and Jacobsen, Hans-Arno},
  booktitle={Int. Middleware Conf. (Middleware)},
  pages={52--63},
  year={2021}
}

@article{zhang2022reaching,
  title={Reaching Consensus in the Byzantine Empire: A Comprehensive Review of BFT Consensus Algorithms},
  author={Zhang, Gengrui and Pan, Fei and Dang'ana, Michael and Mao, Yunhao and Motepalli, Shashank and Zhang, Shiquan and Jacobsen, Hans-Arno},
  journal={arXiv preprint arXiv:2204.03181},
  year={2022}
}

@article{naor2019cogsworth,
  title={Cogsworth: Byzantine view synchronization},
  author={Naor, Oded and Baudet, Mathieu and Malkhi, Dahlia and Spiegelman, Alexander},
  journal={arXiv preprint arXiv:1909.05204},
  year={2019}
}

@inproceedings{naor2020expected,
  title={Expected Linear Round Synchronization: The Missing Link for Linear Byzantine SMR},
  author={Naor, Oded and Keidar, Idit},
  booktitle={Int. Symposium on Distributed Computing (DISC)},
  year={2020},
  organization={Schloss Dagstuhl-Leibniz-Zentrum f{\"u}r Informatik}
}

@inproceedings{bravo2020making,
  title={Making Byzantine consensus live},
  author={Bravo, Manuel and Chockler, Gregory and Gotsman, Alexey},
  booktitle={Int. Symposium on Distributed Computing (DISC)},
  year={2020},
  organization={Schloss Dagstuhl-Leibniz-Zentrum f{\"u}r Informatik}
}

@inproceedings{abraham2019synchronous,
  title={Synchronous Byzantine Agreement with Expected O(1) Rounds, Expected $O(n^2)$ Communication, and Optimal Resilience},
  author={Abraham, Ittai and Devadas, Srinivas and Dolev, Danny and Nayak, Kartik and Ren, Ling},
  booktitle={Int. Conf. on Financial Cryptography and Data Security},
  pages={320--334},
  year={2019},
  organization={Springer}
}

@inproceedings{castro2000proactive,
  title={Proactive Recovery in a Byzantine-Fault-Tolerant System},
  author={Castro, Miguel and Liskov, Barbara},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  year={2000},
  organization={USENIX Association}
}

@inproceedings{van2004chain,
  title={Chain Replication for Supporting High Throughput and Availability.},
  author={Van Renesse, Robbert and Schneider, Fred B},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  volume={4},
  number={91--104},
  year={2004},
  organization={USENIX Association}
}

@article{abraham2017revisiting,
  title={Revisiting fast practical byzantine fault tolerance},
  author={Abraham, Ittai and Gueta, Guy and Malkhi, Dahlia and Alvisi, Lorenzo and Kotla, Rama and Martin, Jean-Philippe},
  journal={arXiv preprint arXiv:1712.01367},
  year={2017}
}

@inproceedings{duan2016practical,
  title={Practical state machine replication with confidentiality},
  author={Duan, Sisi and Zhang, Haibin},
  booktitle={Symposium on Reliable Distributed Systems (SRDS)},
  pages={187--196},
  year={2016},
  organization={IEEE}
}

@inproceedings{padilha2011belisarius,
  title={Belisarius: BFT storage with confidentiality},
  author={Padilha, Ricardo and Pedone, Fernando},
  booktitle={2011 IEEE 10th Int. Symposium on Network Computing and Applications},
  pages={9--16},
  year={2011},
  organization={IEEE}
}

@inproceedings{vassantlal2022cobra,
  title={COBRA: Dynamic Proactive Secret Sharing for Confidential BFT Services},
  author={Vassantlal, Robin and Alchieri, Eduardo and Ferreira, Bernardo and Bessani, Alysson},
  booktitle={Symposium on Security and Privacy (SP)},
  pages={1528--1528},
  year={2022},
  organization={IEEE}
}

@inproceedings{khan2021toward,
  title={Toward Intrusion Tolerance as a Service: Confidentiality in Partially Cloud-Based BFT Systems},
  author={Khan, Maher and Babay, Amy},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={14--25},
  year={2021},
  organization={IEEE}
}

@article{marsh2004codex,
  title={CODEX: A robust and secure secret distribution system},
  author={Marsh, Michael A and Schneider, Fred B},
  journal={Transactions on Dependable and secure Computing},
  volume={1},
  number={1},
  pages={34--47},
  year={2004},
  publisher={IEEE}
}

@inproceedings{bessani2008depspace,
  title={DepSpace: a Byzantine fault-tolerant coordination service},
  author={Bessani, Alysson Neves and Alchieri, Eduardo Pelison and Correia, Miguel and Fraga, Joni Silva},
  booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={163--176},
  year={2008}
}

@inproceedings{cachin2022quick,
  title={Quick Order Fairness},
  author={Cachin, Christian and Mi{\'c}i{\'c}, Jovana and Steinhauer, Nathalie},
  booktitle={Int. Conf. on Financial Cryptography and Data Security (FC)},
  pages={1--18},
  year={2022},
  organization={Springer}
}

@inproceedings{ho2007making,
  title={Making distributed applications robust},
  author={Ho, Chi and Dolev, Danny and Renesse, Robbert van},
  booktitle={Int. Conf. On Principles Of Distributed Systems (OPODIS)},
  pages={232--246},
  year={2007},
  organization={Springer}
}

@inproceedings{fitzi2003efficient,
  title={Efficient player-optimal protocols for strong and differential consensus},
  author={Fitzi, Matthias and Garay, Juan A},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={211--220},
  year={2003}
}

@inproceedings{amiri2024bedrock,
  title={The Bedrock of Byzantine Fault Tolerance: A Unified Platform for $\{$BFT$\}$ Protocols Analysis, Implementation, and Experimentation},
  author={Amiri, Mohammad Javad and Wu, Chenyuan and Agrawal, Divyakant and El Abbadi, Amr and Loo, Boon Thau and Sadoghi, Mohammad},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  pages={371--400},
  year={2024},
  organization={USENIX Association}
}

@inproceedings{nawab2013message,
  title={Message Futures: Fast Commitment of Transactions in Multi-datacenter Environments.},
  author={Nawab, Faisal and Agrawal, Divyakant and El Abbadi, Amr},
  booktitle={Conf. on Innovative Data Systems Research (CIDR)},
  year={2013}
}

@inproceedings{agrawal2013managing,
  title={Managing geo-replicated data in multi-datacenters},
  author={Agrawal, Divyakant and Abbadi, Amr El and Mahmoud, Hatem A and Nawab, Faisal and Salem, Kenneth},
  booktitle={Int. Workshop on Databases in Networked Information Systems},
  pages={23--43},
  year={2013},
  organization={Springer}
}

@article{arun2022scalable,
  title={Scalable Byzantine Fault Tolerance via Partial Decentralization},
  author={Arun, Balaji and Ravindran, Binoy},
  journal={Proc. of the VLDB Endowment},
  volume={15},
  number={9},
  pages={1739--1752},
  year={2022},
  publisher={VLDB Endowment}
}

@article{lamport1998part,
  title={The part-time parliament},
  author={Lamport, Leslie},
  journal={Trans. on Computer Systems (TOCS)},
  volume={16},
  number={2},
  pages={133--169},
  year={1998},
  publisher={ACM}
}

@article{aho1972transitive,
  title={The transitive reduction of a directed graph},
  author={Aho, Alfred V. and Garey, Michael R and Ullman, Jeffrey D.},
  journal={SIAM Journal on Computing},
  volume={1},
  number={2},
  pages={131--137},
  year={1972},
  publisher={SIAM}
}

@inproceedings{kelkar2022order,
  title={Order-fair consensus in the permissionless setting},
  author={Kelkar, Mahimna and Deb, Soubhik and Kannan, Sreeram},
  booktitle={ASIA Public-Key Cryptography Workshop},
  pages={3--14},
  year={2022},
 publisher={ACM}
}


@inproceedings{duplyakin2019design,
  title={The Design and Operation of $\{$CloudLab$\}$},
  author={Duplyakin, Dmitry and Ricci, Robert and Maricq, Aleksander and Wong, Gary and Duerig, Jonathon and Eide, Eric and Stoller, Leigh and Hibler, Mike and Johnson, David and Webb, Kirk and others},
  booktitle={Annual Technical Conf. (ATC)},
  pages={1--14},
  year={2019},
  organization={USENIX Association}
}

@inproceedings{danezis2022narwhal,
  title={Narwhal and Tusk: a DAG-based mempool and efficient BFT consensus},
  author={Danezis, George and Kokoris-Kogias, Lefteris and Sonnino, Alberto and Spiegelman, Alexander},
  booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={34--50},
  year={2022}
}

@inproceedings{keidar2021all,
  title={All you need is dag},
  author={Keidar, Idit and Kokoris-Kogias, Eleftherios and Naor, Oded and Spiegelman, Alexander},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={165--175},
  year={2021},
  publisher={ACM}
}

@article{shrestha2025towards,
  title={Towards Improving Throughput and Scalability of DAG-based BFT SMR},
  author={Shrestha, Nibesh and Kate, Aniket},
  journal={Cryptology ePrint Archive},
  year={2025}
}

@inproceedings{gkagol2019aleph,
  title={Aleph: Efficient atomic broadcast in asynchronous networks with byzantine nodes},
  author={G{\k{a}}gol, Adam and Le{\'s}niak, Damian and Straszak, Damian and {\'S}wi{\k{e}}tek, Micha{\l}},
  booktitle={Conf. on Advances in Financial Technologies (AFT)},
  pages={214--228},
  year={2019},
  publisher={ACM}
}

@inproceedings{gao2022efficient,
  title={Efficient asynchronous byzantine agreement without private setups},
  author={Gao, Yingzi and Lu, Yuan and Lu, Zhenliang and Tang, Qiang and Xu, Jing and Zhang, Zhenfeng},
  booktitle={Int. Conf. on Distributed Computing Systems (ICDCS)},
  pages={246--257},
  year={2022},
  organization={IEEE}
}

@inproceedings{alhaddad2022balanced,
  title={Balanced byzantine reliable broadcast with near-optimal communication and improved computation},
  author={Alhaddad, Nicolas and Das, Sourav and Duan, Sisi and Ren, Ling and Varia, Mayank and Xiang, Zhuolun and Zhang, Haibin},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={399--417},
  year={2022},
  publisher={ACM}
}

@article{danezis2018blockmania,
  title={Blockmania: from block dags to consensus},
  author={Danezis, George and Hrycyszyn, David},
  journal={arXiv preprint arXiv:1809.01620},
  year={2018}
}

@inproceedings{spiegelman2022bullshark,
  title={Bullshark: Dag bft protocols made practical},
  author={Spiegelman, Alexander and Giridharan, Neil and Sonnino, Alberto and Kokoris-Kogias, Lefteris},
  booktitle={ACM SIGSAC Conf. on Computer and Communications Security (CCS)},
  pages={2705--2718},
  year={2022}
}

@inproceedings{xiao2022nezha,
  title={Nezha: Exploiting Concurrency for Transaction Processing in DAG-based Blockchains},
  author={Xiao, Jiang and Zhang, Shijie and Zhang, Zhiwei and Li, Bo and Dai, Xiaohai and Jin, Hai},
  booktitle={Int.Conf. on Distributed Computing Systems (ICDCS)},
  pages={269--279},
  year={2022},
  organization={IEEE}
}

@misc{leveldb,
url = {https://github.com/google/leveldb}
}

@misc{googlecloud,
title ={Google Cloud},
url = {https://cloud.google.com/}
}

@misc{msazure,
title ={Microsoft Azure},
url = {https://azure.microsoft.com/}
}

@misc{netem,
  author ={The Linux Fundation},
  year ={2021},
  title =        "netem",
  lastaccessed ={July 4, 2022},
  url ={https://wiki.linuxfoundation.org/networking/netem}
}


@misc{hunt2024s3select,
  author ={Randall Hunt},
  year ={2024},
  title ={S3 Select and Glacier Select – Retrieving Subsets of Objects},
  url ={https://aws.amazon.com/blogs/aws/s3-glacier-select/}
}


@phdthesis{sabino2016bytam,
  title={Bytam: a byzantine fault tolerant adaptation manager},
  author={Sabino, F},
  year={2016},
  school={Master’s thesis, Instituto Superior T{\'e}cnico, Universidade de Lisboa}
}

@inproceedings{skeen1981nonblocking,
  title={Nonblocking commit protocols},
  author={Skeen, Dale},
  booktitle={ACM SIGMOD Int. Conf. on Management of data},
  pages={133--142},
  year={1981},
  organization={ACM}
}

@article{levy1991optimistic,
  title={An optimistic commit protocol for distributed transaction management},
  author={Levy, Eliezer and Korth, Henry F and Silberschatz, Abraham},
  journal={ACM SIGMOD Record},
  volume={20},
  number={2},
  pages={88--97},
  year={1991},
  publisher={ACM}
}

@inproceedings{zhang2020rethinking,
  title={Rethinking data management systems for disaggregated data centers},
  author={Zhang, Qizhen and Cai, Yifan and Angel, Sebastian and Chen, Ang and Liu, Vincent and Loo, Boon Thau},
  booktitle={Conf. on Innovative Data Systems Research (CIDR)},
  year={2020}
}

@inproceedings{gao2016network,
  title={Network requirements for resource disaggregation},
  author={Gao, Peter X and Narayan, Akshay and Karandikar, Sagar and Carreira, Joao and Han, Sangjin and Agarwal, Rachit and Ratnasamy, Sylvia and Shenker, Scott},
  booktitle={symposium on operating systems design and implementation (OSDI)},
  pages={249--264},
  year={2016},
  organization={USENIX Association}
}

@inproceedings{shan2018legoos,
  title={$\{$LegoOS$\}$: A Disseminated, Distributed $\{$OS$\}$ for Hardware Resource Disaggregation},
  author={Shan, Yizhou and Huang, Yutong and Chen, Yilun and Zhang, Yiying},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={69--87},
  year={2018},
  organization={USENIX Association}
}

@inproceedings{clavin2021framework,
  title={A Framework for Evaluating BFT},
  author={Clavin, James R and Huang, Yue and Wang, Xin and Prakash, Pradeep M and Duan, Sisi and Wang, Jianwu and Peisert, Sean},
  booktitle={Int. Conf. on Parallel and Distributed Systems (ICPADS)},
  pages={193--200},
  year={2021},
  organization={IEEE}
}

@inproceedings{bahsoun2015making,
  title={Making BFT protocols really adaptive},
  author={Bahsoun, Jean-Paul and Guerraoui, Rachid and Shoker, Ali},
  booktitle={Int. Parallel and Distributed Processing Symposium},
  pages={904--913},
  year={2015},
  organization={IEEE}
}

@inproceedings{sangroya2015reusable,
  title={A reusable architecture for dependability and performance benchmarking of cloud services},
  author={Sangroya, Amit and Bouchenak, Sara},
  booktitle={Int. Conf. on Service-Oriented Computing (ICSOC)},
  pages={207--218},
  year={2015},
  organization={Springer}
}

@inproceedings{alqahtani2021bottlenecks,
  title={Bottlenecks in blockchain consensus protocols},
  author={Alqahtani, Salem and Demirbas, Murat},
  booktitle={Int. Conf. on Omni-Layer Intelligent Systems (COINS)},
  pages={1--8},
  year={2021},
  organization={IEEE}
}

@inproceedings{wang2022tool,
  title={Tool: An Efficient and Flexible Simulator for Byzantine Fault-Tolerant Protocols},
  author={Wang, Ping-Lun and Chao, Tzu-Wei and Wu, Chia-Chien and Hsiao, Hsu-Chun},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)},
  pages={287--294},
  year={2022},
  organization={IEEE}
}

@inproceedings{martins2013experiences,
  title={Experiences with fault-injection in a Byzantine fault-tolerant protocol},
  author={Martins, Rolando and Gandhi, Rajeev and Narasimhan, Priya and Pertet, Soila and Casimiro, Ant{\'o}nio and Kreutz, Diego and Ver{\'\i}ssimo, Paulo},
  booktitle={Acm/IFIP/Usenix Int. Conf. on distributed systems platforms and open distributed processing},
  pages={41--61},
  year={2013},
  organization={Springer}
}

@inproceedings{zhang2022optimizing,
  title={Optimizing data-intensive systems in disaggregated data centers with teleport},
  author={Zhang, Qizhen and Chen, Xinyi and Sankhe, Sidharth and Zheng, Zhilei and Zhong, Ke and Angel, Sebastian and Chen, Ang and Liu, Vincent and Loo, Boon Thau},
  booktitle={Int. Conf. on Management of Data},
  pages={1345--1359},
  year={2022}
}

@inproceedings{vahdat2020coming,
  title={Coming of age in the fifth epoch of distributed computing: The power of sustained exponential growth},
  author={Vahdat, Amin},
  booktitle={Conf of the Special Interest Group on Data Communication (SIGCOMM)},
  year={2020},
  organization={ACM}
}

@inproceedings{gu2017efficient,
  title={Efficient memory disaggregation with infiniswap},
  author={Gu, Juncheng and Lee, Youngmoon and Zhang, Yiwen and Chowdhury, Mosharaf and Shin, Kang G},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  pages={649--667},
  year={2017},  
  organization={USENIX Association}
}

@inproceedings{tsai2020disaggregating,
  title={Disaggregating Persistent Memory and Controlling Them Remotely: An Exploration of Passive Disaggregated $\{$Key-Value$\}$ Stores},
  author={Tsai, Shin-Yeh and Shan, Yizhou and Zhang, Yiying},
  booktitle={Annual Technical Conf. (ATC)},
  pages={33--48},
  year={2020},
  organization={USENIX Association}
}

@inproceedings{elmore2011zephyr,
  title={Zephyr: live migration in shared nothing databases for elastic cloud platforms},
  author={Elmore, Aaron J and Das, Sudipto and Agrawal, Divyakant and El Abbadi, Amr},
  booktitle={SIGMOD Int. Conf. on Management of data},
  pages={301--312},
  year={2011},
  organization={ACM}
}

@article{das2011albatross,
  title={Albatross: Lightweight elasticity in shared storage databases for the cloud using live data migration},
  author={Das, Sudipto and Nishimura, Shoji and Agrawal, Divyakant and El Abbadi, Amr},
  journal={Proceedings of the VLDB Endowment},
  volume={4},
  number={8},
  pages={494--505},
  year={2011},
  publisher={VLDB Endowment}
}

@inproceedings{kang2022remus,
  title={Remus: Efficient Live Migration for Distributed Databases with Snapshot Isolation},
  author={Kang, Junbin and Cai, Le and Li, Feifei and Zhou, Xingxuan and Cao, Wei and Cai, Songlu and Shao, Daming},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={2232--2245},
  year={2022},
  organization={ACM}
}

@article{lin2019mgcrab,
  title={MgCrab: transaction crabbing for live migration in deterministic database systems},
  author={Lin, Yu-Shan and Pi, Shao-Kan and Liao, Meng-Kai and Tsai, Ching and Elmore, Aaron and Wu, Shan-Hung},
  journal={Proceedings of the VLDB Endowment},
  volume={12},
  number={5},
  pages={597--610},
  year={2019},
  publisher={VLDB Endowment}
}

@inproceedings{cao2022polardb,
  title={PolarDB-X: An Elastic Distributed Relational Database for Cloud-Native Applications},
  author={Cao, Wei and Li, Feifei and Huang, Gui and Lou, Jianghang and Zhao, Jianwei and He, Dengcheng and Sun, Mengshi and Zhang, Yingqiang and Wang, Sheng and Wu, Xueqiang and others},
  booktitle={Int. Conf. on Data Engineering (ICDE)},
  pages={2859--2872},
  year={2022},
  organization={IEEE}
}

@article{birman2009toward,
  title={Toward a cloud computing research agenda},
  author={Birman, Ken and Chockler, Gregory and van Renesse, Robbert},
  journal={ACM SIGACt News},
  volume={40},
  number={2},
  pages={68--80},
  year={2009},
  publisher={ACM}
}

@article{kuznetsov2010bftw3,
  title={Bftw3: Why? When? Where? workshop on the theory and practice of Byzantine fault tolerance},
  author={Kuznetsov, Petr and Rodrigues, Rodrigo},
  journal={ACM SIGACT News},
  volume={40},
  number={4},
  pages={82--86},
  year={2010},
  publisher={ACM}
}

@inproceedings{driscoll2003byzantine,
  title={Byzantine fault tolerance, from theory to reality},
  author={Driscoll, Kevin and Hall, Brendan and Sivencrona, H{\aa}kan and Zumsteg, Phil},
  booktitle={Int. Conf. on Computer Safety, Reliability, and Security},
  pages={235--248},
  year={2003},
  organization={Springer}
}

@inproceedings{gupta2016bft,
  title={BFT-Bench: Towards a practical evaluation of robustness and effectiveness of BFT protocols},
  author={Gupta, Divya and Perronne, Lucas and Bouchenak, Sara},
  booktitle={Int. Conf. on Distributed Applications and Interoperable Systems},
  pages={115--128},
  year={2016},
  organization={Springer}
}

@inproceedings{neto2025benchmark,
  title={A Benchmark Framework for Byzantine Fault Tolerance Testing Algorithms},
  author={Neto, Jo{\~a}o Miguel Louro and Ozkan, Burcu Kulahcioglu},
  booktitle={Int. Workshop on Formal Methods for Blockchains (FMBC)},
  year={2025}
}

@inproceedings{yandamuri2022communication,
  title={Communication-Efficient BFT Using Small Trusted Hardware to Tolerate Minority Corruption},
  author={Yandamuri, Sravya and Abraham, Ittai and Nayak, Kartik and Reiter, Michael K},
  booktitle={Int. Conf. on Principles of Distributed Systems (OPODIS)},
  year={2022},
}


@inproceedings{cousineau2012tla+,
  title={TLA+ proofs},
  author={Cousineau, Denis and Doligez, Damien and Lamport, Leslie and Merz, Stephan and Ricketts, Daniel and Vanzetto, Hern{\'a}n},
  booktitle={Int. Symposium on Formal Methods (FM)},
  pages={147--154},
  year={2012},
  organization={Springer}
}

@inproceedings{chaudhuri2010verifying,
  title={Verifying safety properties with the TLA+ proof system},
  author={Chaudhuri, Kaustuv and Doligez, Damien and Lamport, Leslie and Merz, Stephan},
  booktitle={Int. Conf., on Automated Reasoning (IJCAR)},
  pages={142--148},
  year={2010},
  organization={Springer}
}

@misc{lin2017distalgo,
  title={DistAlgo: A language for distributed algorithms},
  author={Lin, Bo and Liu, Yanhong A},
  year={2017}
}

@article{wang2022bft,
  title={Bft in blockchains: From protocols to use cases},
  author={Wang, Xin and Duan, Sisi and Clavin, James and Zhang, Haibin},
  journal={ACM Computing Surveys (CSUR)},
  volume={54},
  number={10s},
  pages={1--37},
  year={2022},
  publisher={ACM}
}

@inproceedings{berger2022does,
  title={Does my BFT protocol implementation scale?},
  author={Berger, Christian and Toumia, Sadok Ben and Reiser, Hans P},
  booktitle={Int. Workshop on Distributed Infrastructure for the Common Good},
  pages={19--24},
  year={2022}
}

@article{vukolic2010byzantine,
  title={The Byzantine empire in the intercloud},
  author={Vukoli{\'c}, Marko},
  journal={ACM Sigact News},
  volume={41},
  number={3},
  pages={105--111},
  year={2010},
  publisher={ACM}
}

@inproceedings{yang2022dispersedledger,
  title={{DispersedLedger}:High-Throughput Byzantine Consensus on Variable Bandwidth Networks},
  author={Yang, Lei and Park, Seo Jin and Alizadeh, Mohammad and Kannan, Sreeram and Tse, David},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  pages={493--512},
  year={2022},
  organization={USENIX Association}
}

@inproceedings{gelashvili2022jolteon,
  title={Jolteon and ditto: Network-adaptive efficient consensus with asynchronous fallback},
  author={Gelashvili, Rati and Kokoris-Kogias, Lefteris and Sonnino, Alberto and Spiegelman, Alexander and Xiang, Zhuolun},
  booktitle={Int. Conf. on Financial Cryptography and Data Security},
  pages={296--315},
  year={2022},
  organization={Springer}
}

@article{jalalzai2020fast,
  title={Fast-hotstuff: A fast and resilient hotstuff protocol},
  author={Jalalzai, Mohammad M and Niu, Jianyu and Feng, Chen and Gai, Fangyu},
  journal={arXiv preprint arXiv:2010.11454},
  year={2020}
}

@techreport{team2021diembft,
  title={DiemBFT v4: State Machine Replication in the Diem Blockchain},
  author={Team, Diem},
  year={2021},
  institution={Technical Report. Diem. https://developers. diem. com/papers/diem-consensus~…}
}

@inproceedings{sidell1996data,
  title={Data replication in Mariposa},
  author={Sidell, Jeff and Aoki, Paul M and Sah, Adam and Staelin, Carl and Stonebraker, Michael and Yu, Andrew},
  booktitle={Int. Conf. on Data Engineering (ICDE)},
  pages={485--494},
  year={1996},
  organization={IEEE}
}

@article{hauglid2010dyfram,
  title={DYFRAM: dynamic fragmentation and replica management in distributed database systems},
  author={Hauglid, Jon Olav and Ryeng, Norvald H and N{\o}rv{\aa}g, Kjetil},
  journal={Distributed and Parallel Databases},
  volume={28},
  number={2-3},
  pages={157--185},
  year={2010},
  publisher={Springer}
}

@inproceedings{chiticariu2005dbnotes,
  title={DBNotes: a post-it system for relational databases based on provenance},
  author={Chiticariu, Laura and Tan, Wang-Chiew and Vijayvargiya, Gaurav},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={942--944},
  year={2005},
  organization={ACM}
}


@inproceedings{zhang2021sparta,
  title={Sparta: A heat-budget-based scheduling framework on iot edge systems},
  author={Zhang, Michael and Krintz, Chandra and Wolski, Rich},
  booktitle={Int. Conf. on Edge Computing},
  year={2021}
}

@inproceedings{arnautov2016scone,
  title={{SCONE}: Secure linux containers with intel {SGX}},
  author={Arnautov, Sergei and Trach, Bohdan and Gregor, Franz and Knauth, Thomas and Martin, Andre and Priebe, Christian and Lind, Joshua and Muthukumaran, Divya and O'keeffe, Dan and Stillwell, Mark L and others},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={689--703},
  year={2016},
 organization={USENIX Association}
}

@article{hunt2018ryoan,
  title={Ryoan: A distributed sandbox for untrusted computation on secret data},
  author={Hunt, Tyler and Zhu, Zhiting and Xu, Yuanzhong and Peter, Simon and Witchel, Emmett},
  journal={ACM Transactions on Computer Systems (TOCS)},
  volume={35},
  number={4},
  pages={1--32},
  year={2018},
  publisher={ACM}
}

@article{deveci2015hypergraph,
  title={Hypergraph partitioning for multiple communication cost metrics: Model and methods},
  author={Deveci, Mehmet and Kaya, Kamer and U{\c{c}}ar, Bora and {\c{C}}ataly{\"u}rek, {\"U}mit V},
  journal={Journal of Parallel and Distributed Computing},
  volume={77},
  pages={69--83},
  year={2015},
  publisher={Elsevier}
}

@inproceedings{charron2006improving,
  title={Improving fast paxos: being optimistic with no overhead},
  author={Charron-Bost, Bernadette and Schiper, Andr{\'e}},
  booktitle={Pacific Rim Int. Symposium on Dependable Computing (PRDC)},
  pages={287--295},
  year={2006}
}

@inproceedings{cohen2022aware,
  title={Be aware of your leaders},
  author={Cohen, Shir and Gelashvili, Rati and Kogias, Lefteris Kokoris and Li, Zekun and Malkhi, Dahlia and Sonnino, Alberto and Spiegelman, Alexander},
  booktitle={Int. Conf. on Financial Cryptography and Data Security},
  pages={279--295},
  year={2022},
  organization={Springer}
}

@book{malkhi2019concurrency,
  title={Concurrency: the works of Leslie Lamport},
  author={Malkhi, Dahlia},
  year={2019},
  publisher={ACM}
}

@book{attiya2004distributed,
  title={Distributed computing: fundamentals, simulations, and advanced topics},
  author={Attiya, Hagit and Welch, Jennifer},
  volume={19},
  year={2004},
  publisher={John Wiley \& Sons}
}

@inproceedings{hunt2010zookeeper,
  title={$\{$ZooKeeper$\}$: Wait-free coordination for internet-scale systems},
  author={Hunt, Patrick and Konar, Mahadev and Junqueira, Flavio P and Reed, Benjamin},
  booktitle={Annual Technical Conf. (ATC)},
  year={2010},
  organization={USENIX Association}
}

@inproceedings{burrows2006chubby,
  title={The Chubby lock service for loosely-coupled distributed systems},
  author={Burrows, Mike},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={335--350},
  year={2006},
  organization={USENIX Association}
}

@inproceedings{lamport2009vertical,
  title={Vertical paxos and primary-backup replication},
  author={Lamport, Leslie and Malkhi, Dahlia and Zhou, Lidong},
  booktitle={symposium on Principles of distributed computing (PODC)},
  pages={312--313},
  year={2009},
  organization={ACM}
}

@inproceedings{sultana2021flightplan,
  title={Flightplan: Dataplane disaggregation and placement for p4 programs},
  author={Sultana, Nik and Sonchack, John and Giesen, Hans and Pedisich, Isaac and Han, Zhaoyang and Shyamkumar, Nishanth and Burad, Shivani and DeHon, Andr{\'e} and Loo, Boon Thau},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  pages={571--592},
  year={2021},
  organization={USENIX Association}
}

@book{weikum2002transactional,
  title={Transactional information systems: theory, algorithms, and the practice of concurrency control and recovery},
  author={Weikum, Gerhard and Vossen, Gottfried},
  year={2002},
  publisher={Morgan Kaufmann}
}

@article{mohan1992aries,
  title={ARIES: A transaction recovery method supporting fine-granularity locking and partial rollbacks using write-ahead logging},
  author={Mohan, Chandrasekaran and Haderle, Don and Lindsay, Bruce and Pirahesh, Hamid and Schwarz, Peter},
  journal={ACM Transactions on Database Systems (TODS)},
  volume={17},
  number={1},
  pages={94--162},
  year={1992},
}

@article{curino2010schism,
  title={Schism: a workload-driven approach to database replication and partitioning},
  author={Curino, Carlo and Jones, Evan Philip Charles and Zhang, Yang and Madden, Samuel R},
  journal={Proceedings of the VLDB Endowment},
  volume={3},
  number={1},
  year={2010},
  publisher={VLDB Endowment}
}


@article{yamada2022scalar,
  title={Scalar DL: Scalable and practical Byzantine fault detection for transactional database systems},
  author={Yamada, Hiroyuki and Nemoto, Jun},
  journal={Proceedings of the VLDB Endowment},
  volume={15},
  number={7},
  pages={1324--1336},
  year={2022},
  publisher={VLDB Endowment}
}

@inproceedings{cooper2010benchmarking,
  title={Benchmarking cloud serving systems with YCSB},
  author={Cooper, Brian F and Silberstein, Adam and Tam, Erwin and Ramakrishnan, Raghu and Sears, Russell},
  booktitle={symposium on Cloud computing (SoCC)},
  pages={143--154},
  year={2010}
}

@inproceedings{liu2012research,
  title={Research on the improvement of MongoDB Auto-Sharding in cloud environment},
  author={Liu, Yimeng and Wang, Yizhi and Jin, Yi},
  booktitle={Int. Conf. on Computer Science and Education (ICCSE)},
  pages={851--854},
  year={2012},
  organization={IEEE}
}

@article{cahill2009serializable,
  title={Serializable isolation for snapshot databases},
  author={Cahill, Michael J and R{\"o}hm, Uwe and Fekete, Alan D},
  journal={Transactions on Database Systems (TODS)},
  volume={34},
  number={4},
  pages={1--42},
  year={2009},
  publisher={ACM}
}


@inproceedings{wu2025bftbrain,
  title={$\{$BFTBrain$\}$: Adaptive $\{$BFT$\}$ Consensus with Reinforcement Learning},
  author={Wu, Chenyuan and Qin, Haoyun and Amiri, Mohammad Javad and Loo, Boon Thau and Malkhi, Dahlia and Marcus, Ryan},
  booktitle={22nd USENIX Symposium on Networked Systems Design and Implementation (NSDI 25)},
  pages={1563--1583},
  year={2025}
}

@article{wu2024towardsbft,
  title={Towards Truly Adaptive Byzantine Fault-Tolerant Consensus},
  author={Wu, Chenyuan and Qin, Haoyun and Amiri, Mohammad Javad and Loo, Boon Thau and Malkhi, Dahlia and Marcus, Ryan},
  journal={ACM SIGOPS Operating Systems Review},
  volume={58},
  number={1},
  pages={15--22},
  year={2024},
  publisher={ACM}
}

@article{qin2024bftgym,
  title={BFTGym: An Interactive Playground for BFT Protocols},
  author={Qin, Haoyun and Wu, Chenyuan and Amiri, Mohammad Javad and Marcus, Ryan and Loo, Boon Thau},
  journal={Proceedings of the VLDB Endowment},
  volume={17},
  number={12},
  pages={4261--4264},
  year={2024},
  publisher={VLDB Endowment}
}

@inproceedings{amiri2024distributed,
  title={Distributed Transaction Processing in Untrusted Environments.},
  author={Amiri, Mohammad Javad and Agrawal, Divyakant and El Abbadi, Amr and Loo, Boon Thau},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={570--579},
  year={2024},
  organization={ACM}
}

@article{mehta2023towards,
  title={Towards Adaptive Fault-Tolerant Sharded Databases (Extended Abstracts)},
  author={Mehta, Bhavana and C. A, Neelesh and S. Iyer, Prashanth and Amiri, Mohammad Javad and Loo, Boon Thau and Marcus, Ryan},
  booktitle={Workshop on Applied AI for Database Systems and Applications(AIDB@VLDB)},
  year={2023},
  publisher={CEUR Workshop Proceedings (CEUR-WS.org)}
}

@article{li2024sok,
  title={SoK: Consensus for Fair Message Ordering},
  author={Li, Zhuolun and Pournaras, Evangelos},
  journal={arXiv preprint arXiv:2411.09981},
  year={2024}
}

@inproceedings{malkhi2022maximal,
  title={Maximal Extractable Value (MEV) Protection on a DAG},
  author={Malkhi, Dahlia and Szalachowski, Pawel},
  booktitle={Int. Conf. on Blockchain Economics, Security and Protocols (Tokenomics)},
  pages={1--17},
  year={2022},
}

@inproceedings{dai2024lightdag,
  title={LightDAG: A low-latency DAG-based BFT consensus through lightweight broadcast},
  author={Dai, Xiaohai and Wang, Guanxiong and Xiao, Jiang and Guo, Zhengxuan and Hao, Rui and Xie, Xia and Jin, Hai},
  booktitle={Int. Parallel and Distributed Processing Symposium (IPDPS)},
  pages={998--1008},
  year={2024},
  organization={IEEE}
}

@inproceedings{dai2023gradeddag,
  title={GradedDAG: An asynchronous DAG-based BFT consensus with lower latency},
  author={Dai, Xiaohai and Zhang, Zhaonan and Xiao, Jiang and Yue, Jingtao and Xie, Xia and Jin, Hai},
  booktitle={Int. Symposium on Reliable Distributed Systems (SRDS)},
  pages={107--117},
  year={2023},
  organization={IEEE}
}

@inproceedings{spiegelman2024shoal,
  title={Shoal: Improving dag-bft latency and robustness},
  author={Spiegelman, Alexander and Arun, Balaji and Gelashvili, Rati and Li, Zekun},
  booktitle={Int. Conf. on Financial Cryptography and Data Security (FC)},
  pages={92--109},
  year={2024},
  organization={Springer}
}

@inproceedings{raikwar2024sok,
  title={SoK: DAG-Based Consensus Protocols},
  author={Raikwar, Mayank and Polyanskii, Nikita and Müller, Sebastian},
  booktitle={Int. Conf. on Blockchain and Cryptocurrency (ICBC)},
  pages={1--18},
  year={2024},
  publisher={IEEE},
}

@inproceedings{jovanovic2025mahi,
  title={Mahi-mahi: Low-latency asynchronous bft dag-based consensus},
  author={Jovanovic, Philipp and Kokoris-Kogias, Lefteris and Kumara, Bryan and Sonnino, Alberto and Tennage, Pasindu and Zablotchi, Igor},
  booktitle={2025 IEEE 45th International Conference on Distributed Computing Systems (ICDCS)},
  pages={549--559},
  year={2025},
  organization={IEEE}
}

@inproceedings{arun2025shoal++,
  title={Shoal++: High Throughput DAG BFT Can Be Fast and Robust!},
  author={Arun, Balaji and Li, Zekun and Suri-Payer, Florian and Das, Sourav and Spiegelman, Alexander},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  year={2025},
  organization={USENIX Association}
}

@inproceedings{malkhi2024bbca,
  title={BBCA-CHAIN: Low latency, high throughput BFT consensus on a DAG},
  author={Malkhi, Dahlia and Stathakopoulou, Chrysoula and Yin, Maofan},
  booktitle={Int. Conf. on Financial Cryptography and Data Security (FC)},
  pages={51--73},
  year={2024},
  organization={Springer}
}

@article{dai2024remora,
  title={Remora: A low-latency dag-based bft through optimistic paths},
  author={Dai, Xiaohai and Li, Wei and Wang, Guanxiong and Xiao, Jiang and Chen, Haoyang and Li, Shufei and Zomaya, Albert Y and Jin, Hai},
  journal={Transactions on Computers},
  year={2024},
  publisher={IEEE}
}

@article{dai2024wahoo,
  title={Wahoo: A dag-based bft consensus with low latency and low communication overhead},
  author={Dai, Xiaohai and Zhang, Zhaonan and Guo, Zhengxuan and Ding, Chaozheng and Xiao, Jiang and Xie, Xia and Hao, Rui and Jin, Hai},
  journal={Transactions on Information Forensics and Security},
  year={2024},
  publisher={IEEE}
}

@inproceedings{shrestha2024sailfish,
  title={Sailfish: Towards Improving the Latency of DAG-based BFT},
  author={Shrestha, Nibesh and Shrothrium, Rohan and Kate, Aniket and Nayak, Kartik},
  booktitle={Symposium on Security and Privacy (SP)},
  pages={21--21},
  year={2024},
  organization={IEEE}
}

@inproceedings{cheng2024shardag,
  title={Shardag: Scaling dag-based blockchains via adaptive sharding},
  author={Cheng, Feng and Xiao, Jiang and Liu, Cunyang and Zhang, Shijie and Zhou, Yifan and Li, Bo and Li, Baochun and Jin, Hai},
  booktitle={Int. Conf. on Data Engineering (ICDE)},
  pages={2068--2081},
  year={2024},
  organization={IEEE}
}

@inproceedings{giridharan2024autobahn,
  title={Autobahn: Seamless high speed BFT},
  author={Giridharan, Neil and Suri-Payer, Florian and Abraham, Ittai and Alvisi, Lorenzo and Crooks, Natacha},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={1--23},
  year={2024},
  organization={ACM SIGOPS}
}

@inproceedings{wang2021polyjuice,
  title={Polyjuice:$\{$High-Performance$\}$ transactions via learned concurrency control},
  author={Wang, Jiachen and Ding, Ding and Wang, Huan and Christensen, Conrad and Wang, Zhaoguo and Chen, Haibo and Li, Jinyang},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={198--216},
  year={2021},
  organization={USENIX}
}

@article{nawab2024consensus,
  title={Consensus in Data Management: With Use Cases in Edge-Cloud and Blockchain Systems},
  author={Nawab, Faisal and Sadoghi, Mohammad},
  journal={Proceedings of the VLDB Endowment},
  volume={17},
  number={12},
  pages={4233--4236},
  year={2024},
  publisher={VLDB Endowment}
}

@misc{aws_adaptive,
  title = {How Amazon DynamoDB Adaptive Capacity Accommodates Uneven Data Access Patterns (or Why What You Know About DynamoDB Might Be Outdated)},
  author = {{Amazon Web Services}},
  year = {2018},
  howpublished = {\url{https://aws.amazon.com/blogs/database/how-amazon-dynamodb-adaptive-capacity-accommodates-uneven-data-access-patterns-or-why-what-you-know-about-dynamodb-might-be-outdated/}},
  note = {Accessed: 2025-04-16}
}

@inproceedings{agrawal2011database,
  title={Database scalability, elasticity, and autonomy in the cloud},
  author={Agrawal, Divyakant and El Abbadi, Amr and Das, Sudipto and Elmore, Aaron J},
  booktitle={Int. conf. on Database Systems for Advanced Applications (DASFAA)},
  pages={2--15},
  year={2011},
  organization={Springer}
}

@article{shafiq2021load,
  title={A load balancing algorithm for the data centres to optimize cloud computing applications},
  author={Shafiq, Dalia Abdulkareem and Jhanjhi, Noor Zaman and Abdullah, Azween and Alzain, Mohammed A},
  journal={Ieee Access},
  volume={9},
  pages={41731--41744},
  year={2021},
  publisher={IEEE}
}


@article{dewitt1992parallel,
  title={Parallel database systems: The future of high performance database systems},
  author={DeWitt, David and Gray, Jim},
  journal={Communications of the ACM},
  volume={35},
  number={6},
  pages={85--98},
  year={1992},
  publisher={ACM}
}

@inproceedings{jones2010low,
  title={Low overhead concurrency control for partitioned main memory databases},
  author={Jones, Evan PC and Abadi, Daniel J and Madden, Samuel},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={603--614},
  year={2010},
  organization={ACM}
}

@inproceedings{armenatzoglou2022amazon,
  title={Amazon Redshift re-invented},
  author={Armenatzoglou, Nikos and Basu, Sanuj and Bhanoori, Naga and Cai, Mengchu and Chainani, Naresh and Chinta, Kiran and Govindaraju, Venkatraman and Green, Todd J and Gupta, Monish and Hillig, Sebastian and others},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={2205--2217},
  year={2022},
  organization={ACM}
}

@article{chang2008bigtable,
  title={Bigtable: A distributed storage system for structured data},
  author={Chang, Fay and Dean, Jeffrey and Ghemawat, Sanjay and Hsieh, Wilson C and Wallach, Deborah A and Burrows, Mike and Chandra, Tushar and Fikes, Andrew and Gruber, Robert E},
  journal={ACM Transactions on Computer Systems (TOCS)},
  volume={26},
  number={2},
  pages={1--26},
  year={2008},
  publisher={ACM New York, NY, USA}
}

@article{chaiken2008scope,
  title={Scope: easy and efficient parallel processing of massive data sets},
  author={Chaiken, Ronnie and Jenkins, Bob and Larson, Per-{\AA}ke and Ramsey, Bill and Shakib, Darren and Weaver, Simon and Zhou, Jingren},
  journal={Proceedings of the VLDB Endowment},
  volume={1},
  number={2},
  pages={1265--1276},
  year={2008},
  publisher={VLDB Endowment}
}

@misc{riak,
  title = {Riak},
  howpublished = {https://riak.com/},
}

@article{lakshman2010cassandra,
  title={Cassandra: a decentralized structured storage system},
  author={Lakshman, Avinash and Malik, Prashant},
  journal={operating systems review},
  volume={44},
  number={2},
  pages={35--40},
  year={2010},
  publisher={ACM SIGOPS}
}

@misc{mongodb,
  author       = {MongoDB},
  title        = {MongoDB},
  howpublished = {\url{https://www.mongodb.com/}},
  year         = {2026},
  note         = {Accessed: 2026-05-06}
}

@article{howard2023confidential,
  title={Confidential Consortium Framework: Secure Multiparty Applications with Confidentiality, Integrity, and High Availability},
  author={Howard, Heidi and Alder, Fritz and Ashton, Edward and Chamayou, Amaury and Clebsch, Sylvan and Costa, Manuel and Delignat-Lavaud, Antoine and Fournet, C{\'e}dric and Jeffery, Andrew and Kerner, Matthew and others},
  journal={Proceedings of the VLDB Endowment},
  volume={17},
  number={2},
  pages={225--240},
  year={2023},
  publisher={VLDB Endowment}
}

@book{gray1992benchmark,
  title={Benchmark handbook: for database and transaction processing systems},
  author={Gray, Jim},
  year={1992},
  publisher={Morgan Kaufmann Publishers Inc.}
}

@article{zhang2021towards,
  title={Towards cost-effective and elastic cloud database deployment via memory disaggregation},
  author={Zhang, Yingqiang and Ruan, Chaoyi and Li, Cheng and Yang, Xinjun and Cao, Wei and Li, Feifei and Wang, Bo and Fang, Jing and Wang, Yuhui and Huo, Jingze and others},
  journal={Proceedings of the VLDB Endowment},
  volume={14},
  number={10},
  pages={1900--1912},
  year={2021},
  publisher={VLDB Endowment}
}

@inproceedings{cao2021polardb,
  title={Polardb serverless: A cloud native database for disaggregated data centers},
  author={Cao, Wei and Zhang, Yingqiang and Yang, Xinjun and Li, Feifei and Wang, Sheng and Hu, Qingda and Cheng, Xuntao and Chen, Zongzhi and Liu, Zhenjun and Fang, Jing and others},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={2477--2489},
  year={2021},
  organization={ACM}
}

@article{kang2025hotstuff,
  title={Hotstuff-1: Linear consensus with one-phase speculation},
  author={Kang, Dakai and Gupta, Suyash and Malkhi, Dahlia and Sadoghi, Mohammad},
  journal={Proceedings of the ACM on Management of Data},
  volume={3},
  number={3},
  pages={1--29},
  year={2025},
  publisher={ACM}
}

@article{hong2023gridb,
  title={GriDB: Scaling Blockchain Database via Sharding and Off-Chain Cross-Shard Mechanism},
  author={Hong, Zicong and Guo, Song and Zhou, Enyuan and Chen, Wuhui and Huang, Huawei and Zomaya, Albert},
  journal={Proceedings of the VLDB Endowment},
  volume={16},
  number={7},
  pages={1685--1698},
  year={2023},
  publisher={VLDB Endowment}
}



@article{sun2025intime,
  title={InTime: Towards Performance Predictability In Byzantine Fault Tolerant Proof-of-Stake Consensus},
  author={Sun, Weijie and Xu, Zihuan and Ni, Wangze and Chen, Lei},
  journal={Proceedings of the ACM on Management of Data},
  volume={3},
  number={1},
  pages={1--27},
  year={2025},
  publisher={ACM}
}

@article{peng2022neuchain,
  title={Neuchain: a fast permissioned blockchain system with deterministic ordering},
  author={Peng, Zeshun and Zhang, Yanfeng and Xu, Qian and Liu, Haixu and Gao, Yuxiao and Li, Xiaohua and Yu, Ge},
  journal={Proceedings of the VLDB Endowment},
  volume={15},
  number={11},
  pages={2585--2598},
  year={2022},
  publisher={VLDB Endowment}
}

@book{lampson1979crash,
  title={Crash recovery in a distributed data storage system},
  author={Lampson, Butler W and Sturgis, Howard E},
  year={1979},
  publisher={Xerox Palo Alto Research Center Palo Alto, California}
}

@inproceedings{gupta2001scalable,
  title={On scalable and efficient distributed failure detectors},
  author={Gupta, Indranil and Chandra, Tushar D and Goldszmidt, Germ{\'a}n S},
  booktitle={ACM symposium on Principles of distributed computing (PODC)},
  pages={170--179},
  year={2001}
}

@inproceedings{kawazoe1997heartbeat,
  title={Heartbeat: A timeout-free failure detector for quiescent reliable communication},
  author={Kawazoe Aguilera, Marcos and Chen, Wei and Toueg, Sam},
  booktitle={Int. Workshop on Distributed Algorithms},
  pages={126--140},
  year={1997},
  organization={Springer}
}

@inproceedings{almeida1996timing,
  title={Timing Failure Detection and Real-Time Group Communication in},
  author={Almeida, Carlos and Ver{\i}ssimo, Paulo},
  booktitle={Euromicro Workshop on Real-Time Systems},
  volume={96},
  pages={230},
  year={1996},
  organization={IEEE}
}

@inproceedings{narzul1999probabilistic,
  title={Probabilistic analysis of a group failure detection protocol},
  author={Narzul, Le and others},
  booktitle={Int. Workshop on Object-Oriented Real-Time Dependable Systems},
  pages={156--162},
  year={1999},
  organization={IEEE}
}

@article{chen2002quality,
  title={On the quality of service of failure detectors},
  author={Chen, Wei and Toueg, Sam and Aguilera, Marcos Kawazoe},
  journal={IEEE Transactions on computers},
  volume={51},
  number={5},
  pages={561--580},
  year={2002},
  publisher={IEEE}
}

@inproceedings{fetzer1996fail,
  title={Fail-awareness in timed asynchronous systems},
  author={Fetzer, Christof and Cristian, Flaviu},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={314--321},
  year={1996},
organization={ACM}
}

@inproceedings{van1998gossip,
  title={A gossip-style failure detection service},
  author={Van Renesse, Robbert and Minsky, Yaron and Hayden, Mark},
  booktitle={IFIP Int. Conf. on Distributed Systems Platforms and Open Distributed Processing (Middleware)},
  pages={55--70},
  year={1998},
  organization={Springer}
}

@article{schultz2021design,
  title={Design and analysis of a logless dynamic reconfiguration protocol},
  author={Schultz, William and Zhou, Siyuan and Dardik, Ian and Tripakis, Stavros},
  journal={arXiv preprint arXiv:2102.11960},
  year={2021}
}

@article{schiper2006dynamic,
  title={Dynamic group communication},
  author={Schiper, Andr{\'e}},
  journal={Distributed Computing},
  volume={18},
  number={5},
  pages={359--374},
  year={2006},
  publisher={Springer}
}

@inproceedings{lynch2002rambo,
  title={RAMBO: A reconfigurable atomic memory service for dynamic networks},
  author={Lynch, Nancy and Shvartsman, Alex A},
  booktitle={Int. Symposium on Distributed Computing (DISC)},
  pages={173--190},
  year={2002},
  organization={Springer}
}

@book{kshemkalyani2011distributed,
  title={Distributed Computing: Principles, Algorithms, and Systems},
  author={Kshemkalyani, A.D. and Singhal, M.},
  isbn={9781139470315},
  url={https://books.google.com/books?id=G7SZ32dPuLgC},
  year={2011},
  publisher={Cambridge University Press}
}


@inproceedings{antonopoulos2019socrates,
  title={Socrates: The new sql server in the cloud},
  author={Antonopoulos, Panagiotis and Budovski, Alex and Diaconu, Cristian and Hernandez Saenz, Alejandro and Hu, Jack and Kodavalla, Hanuma and Kossmann, Donald and Lingam, Sandeep and Minhas, Umar Farooq and Prakash, Naveen and others},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={1743--1756},
  year={2019},
  organization={ACM}
}


@article{dong2023disaggregating,
  title={Disaggregating rocksdb: A production experience},
  author={Dong, Siying and P, Shiva Shankar and Pan, Satadru and Ananthabhotla, Anand and Ekambaram, Dhanabal and Sharma, Abhinav and Dayal, Shobhit and Parikh, Nishant Vinaybhai and Jin, Yanqin and Kim, Albert and others},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  volume={1},
  number={2},
  pages={1--24},
  year={2023},
  organization={ACM}
}

@inproceedings{vuppalapati2020building,
  title={Building an elastic query engine on disaggregated storage},
  author={Vuppalapati, Midhul and Miron, Justin and Agarwal, Rachit and Truong, Dan and Motivala, Ashish and Cruanes, Thierry},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  pages={449--462},
  year={2020},
  organization={USENIX Association}
}

@inproceedings{babel2025mysticeti,
  title={MYSTICETI: Reaching the Latency Limits with Uncertified DAGs},
  author={Babel, Kushal and Chursin, Andrey and Danezis, George and Kichidis, Anastasios and Kokoris-Kogias, Lefteris and Koshy, Arun and Sonnino, Alberto and Tian, Mingwei},
  booktitle={Network and Distributed Systems Security Symposium (NDSS)},
  year={2025}
}

@inproceedings{sherr2007towards,
  title={Towards Application-Aware Anonymous Routing.},
  author={Sherr, Micah and Loo, Boon Thau and Blaze, Matt},
  booktitle={Workshop on Hot Topics in Security (HotSec)},
  year={2007},
  organization={USENIX Association}
}

@article{zhang2024no,
  title={No fish is too big for flash boys! frontrunning on DAG-based blockchains},
  author={Zhang, Jianting and Kate, Aniket},
  journal={Cryptology ePrint Archive},
  year={2024}
}

@article{whittaker2021matchmaker,
  title={[Solution] Matchmaker Paxos: A Reconfigurable Consensus Protocol},
  author={Michael J. Whittaker and Neil Giridharan and Adriana Szekeres and Joseph M Hellerstein and Heidi Howard and Faisal Nawab and Ion Stoica},
  journal={J. Syst. Res.},
  year={2021},
  volume={1},
}

@INPROCEEDINGS{xiong2025recraft,
  author={Xiong, Kezhi and Moon, Soonwon and Kang, Joshua H. and Curto, Bryant and Kim, Jieung and Shin, Ji-Yong},
  booktitle={Int. Conf. on Dependable Systems and Networks (DSN)}, 
  title={ReCraft: Self-Contained Split, Merge, and Membership Change of Raft Protocol}, 
  pages={157-170},
  year={2025},
  organization={IEEE}
}

@phdthesis{ongaro2014consensus,
  author={Diego Ongaro},
  title={Consensus: Bridging Theory and Practice},
  school={Stanford University},
  year={2014},
  doi={10.5555/AAI28121474},
  url={https://dl.acm.org/doi/10.5555/AAI28121474}
}

@article{stathakopoulou2022mir,
  title={Mir-bft: Scalable and robust bft for decentralized networks},
  author={Stathakopoulou, Chrysoula and David, Tudor and Pavlovic, Matej and Vukolic, Marko},
  journal={Journal of Systems Research},
  volume={2},
  number={1},
  pages={3},
  year={2022}
}

@inproceedings{lyu2025ladon,
  title={Ladon: High-performance multi-BFT consensus via dynamic global ordering},
  author={Lyu, Hanzheng and Xie, Shaokang and Niu, Jianyu and Feng, Chen and Zhang, Yinqian and Beschastnikh, Ivan},
  booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={226--242},
  year={2025}
}

@inproceedings{lyu2025orthrus,
  title={Orthrus: accelerating multi-BFT consensus through concurrent partial ordering of transactions},
  author={Lyu, Hanzheng and Xie, Shaokang and Niu, Jianyu and Beschastnikh, Ivan and Zhang, Yinqian and Sadeghi, Mohammad and Feng, Chen},
  booktitle={Int. Conf. on Data Engineering (ICDE)},
  pages={2615--2627},
  year={2025},
  organization={IEEE}
}

@inproceedings{shoup2024sing,
  title={Sing a Song of Simplex},
  author={Shoup, Victor},
  booktitle={Int. Symposium on Distributed Computing (DISC)},
  year={2024}
}

@article{mehta2025adaptive,
  title={Adaptive Sharding in Untrusted Environments},
  author={Mehta, Bhavana and Baghel, Nupur and Amiri, Mohammad Javad and Loo, Boon Thau and Marcus, Ryan},
  journal={Proceedings of the ACM on Management of Data (SIGMOD)},
  volume={3},
  number={6},
  pages={1--28},
  year={2025},
  publisher={ACM}
}

@article{kang2025fairdag,
  title={FairDAG: consensus fairness over multi-proposer causal design},
  author={Kang, Dakai and Chen, Junchao and Dinh, Tien Tuan Anh and Sadoghi, Mohammad},
  journal={Proceedings of the VLDB Endowment},
  volume={19},
  number={2},
  pages={265--278},
  year={2025},
  publisher={VLDB Endowment}
}

@book{silberschatz2020database,
  title={Database system concepts, Seventh Edition },
  author={Silberschatz, Abraham and Korth, Henry F and S. Sudarshan},
  publisher={McGraw-Hill Book Company},
  year={2020},
  isbn={9780078022159}
}

@article{herlihy1990linearizability,
  title={Linearizability: A correctness condition for concurrent objects},
  author={Herlihy, Maurice and Wing, Jeannette M},
  journal={Transactions on Programming Languages and Systems (TOPLAS)},
  volume={12},
  number={3},
  pages={463--492},
  year={1990},
  publisher={ACM}
}

@article{gilbert2002brewer,
  title={Brewer's conjecture and the feasibility of consistent, available, partition-tolerant web services},
  author={Gilbert, Seth and Lynch, Nancy},
  journal={Sigact News},
  volume={33},
  number={2},
  pages={51--59},
  year={2002},
  publisher={ACM}
}

@article{schultz2019tunable,
  title={Tunable consistency in mongodb},
  author={Schultz, William and Avitabile, Tess and Cabral, Alyson},
  journal={Proceedings of the VLDB Endowment},
  volume={12},
  number={12},
  pages={2071--2081},
  year={2019},
  publisher={VLDB Endowment}
}

@inproceedings{terry2013consistency,
  title={Consistency-based service level agreements for cloud storage},
  author={Terry, Douglas B and Prabhakaran, Vijayan and Kotla, Ramakrishna and Balakrishnan, Mahesh and Aguilera, Marcos K and Abu-Libdeh, Hussam},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={309--324},
  year={2013},
  organization={ACM}
}

@inproceedings{guerraoui2016incremental,
  title={Incremental consistency guarantees for replicated objects},
  author={Guerraoui, Rachid and Pavlovic, Matej and Seredinschi, Dragos-Adrian},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={169--184},
  year={2016},
  organization={USENIX}
}

@article{abadi2012consistency,
  title={Consistency tradeoffs in modern distributed database system design: CAP is only part of the story},
  author={Abadi, Daniel},
  journal={Computer},
  volume={45},
  number={2},
  pages={37--42},
  year={2012},
  publisher={IEEE}
}

@article{brewer2012cap,
  title={CAP twelve years later: How the" rules" have changed},
  author={Brewer, Eric},
  journal={Computer},
  volume={45},
  number={2},
  pages={23--29},
  year={2012},
  publisher={IEEE}
}


@article{cooper2008pnuts,
  title={Pnuts: Yahoo!’s hosted data serving platform},
  author={Cooper, Brian F and Ramakrishnan, Raghu and Srivastava, Utkarsh and Silberstein, Adam and Bohannon, Philip and Jacobsen, Hans-Arno and Puz, Nick and Weaver, Daniel and Yerneni, Ramana},
  journal={Proceedings of the VLDB Endowment},
  volume={1},
  number={2},
  pages={1277--1288},
  year={2008},
  publisher={VLDB Endowment}
}

@inproceedings{bailis2015feral,
  title={Feral concurrency control: An empirical investigation of modern application integrity},
  author={Bailis, Peter and Fekete, Alan and Franklin, Michael J and Ghodsi, Ali and Hellerstein, Joseph M and Stoica, Ion},
  booktitle={Int. Conf. on Management of Data (SIGMOD)},
  pages={1327--1342},
  year={2015},
  organization={ACM}
}

@article{kraska2009consistency,
  title={Consistency rationing in the cloud: Pay only when it matters},
  author={Kraska, Tim and Hentschel, Martin and Alonso, Gustavo and Kossmann, Donald},
  journal={Proceedings of the VLDB Endowment},
  volume={2},
  number={1},
  pages={253--264},
  year={2009},
  publisher={VLDB Endowment}
}


@inproceedings{li2012making,
  title={Making Geo-Replicated systems fast as possible, consistent when necessary},
  author={Li, Cheng and Porto, Daniel and Clement, Allen and Gehrke, Johannes and Pregui{\c{c}}a, Nuno and Rodrigues, Rodrigo},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  pages={265--278},
  year={2012},
  organization={USENIX Association}
}

@article{kuraj2025peepco,
  title={Peepco: Batch-Based Consistency Optimization},
  author={Kuraj, Ivan and Feser, John and Polikarpova, Nadia and Solar-Lezama, Armando},
  journal={Proceedings of the ACM on Programming Languages},
  volume={9},
  number={OOPSLA1},
  pages={1101--1129},
  year={2025},
  publisher={ACM}
}

@article{xu2026performant,
  title={Performant Synchronization in Geo-Distributed Databases},
  author={Xu, Duling and Li, Tong and Sun, Zegang and Chen, Zheng and Zhou, Weixing and Zhang, Yanfeng and Lu, Wei and Du, Xiaoyong},
  journal={Proceedings of the ACM on Management of Data (SIGMOD)},
  volume={4},
  pages={1--28},
  year={2026},
  publisher={ACM}
}

@inproceedings{bravo2021unistore,
  title={$\{$UniStore$\}$: A fault-tolerant marriage of causal and strong consistency},
  author={Bravo, Manuel and Gotsman, Alexey and de R{\'e}gil, Borja and Wei, Hengfeng},
  booktitle={Annual Technical Conf. (ATC)},
  pages={923--937},
  year={2021},
  organization={USENIX Association}
}

@inproceedings{dragojevic2015no,
  title={No compromises: distributed transactions with consistency, availability, and performance},
  author={Dragojevi{\'c}, Aleksandar and Narayanan, Dushyanth and Nightingale, Edmund B and Renzelmann, Matthew and Shamis, Alex and Badam, Anirudh and Castro, Miguel},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={54--70},
  year={2015}
}

@inproceedings{kraska2013mdcc,
  title={MDCC: Multi-data center consistency},
  author={Kraska, Tim and Pang, Gene and Franklin, Michael J and Madden, Samuel and Fekete, Alan},
  booktitle={European Conference on Computer Systems (EuroSys)},
  pages={113--126},
  year={2013},
  organization={ACM}
}

@inproceedings{du2014gentlerain,
  title={Gentlerain: Cheap and scalable causal consistency with physical clocks},
  author={Du, Jiaqing and Iorgulescu, C{\u{a}}lin and Roy, Amitabha and Zwaenepoel, Willy},
  booktitle={Symposium on Cloud Computing (SoCC)},
  pages={1--13},
  year={2014},
  organization={ACM}
}

@inproceedings{lloyd2013stronger,
  title={Stronger Semantics for $\{$Low-Latency$\}$$\{$Geo-Replicated$\}$ Storage},
  author={Lloyd, Wyatt and Freedman, Michael J and Kaminsky, Michael and Andersen, David G},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  pages={313--328},
  year={2013},
  organization={USENIX}
}

@article{viotti2016consistency,
  title={Consistency in non-transactional distributed storage systems},
  author={Viotti, Paolo and Vukoli{\'c}, Marko},
  journal={ACM Computing Surveys (CSUR)},
  volume={49},
  number={1},
  pages={1--34},
  year={2016},
  publisher={ACM}
}

@article{freitas2025survey,
  title={A Survey on the State of the Art of Causally Consistent Cloud Systems},
  author={Freitas, Diana and Degrandis, Paul and Boldt Sousa, Tiago},
  journal={ACM Computing Surveys},
  volume={57},
  number={9},
  pages={1--36},
  year={2025},
  publisher={ACM}
}

@article{zhang2024causalmesh,
  title={CausalMesh: A Causal Cache for Stateful Serverless Computing},
  author={Zhang, Haoran and Mu, Shuai and Angel, Sebastian and Liu, Vincent},
  journal={Proceedings of the VLDB Endowment},
  volume={17},
  number={13},
  year={2024},
  publisher={VLDB Endowment}
}

@article{terry1995managing,
  title={Managing update conflicts in Bayou, a weakly connected replicated storage system},
  author={Terry, Douglas B and Theimer, Marvin M and Petersen, Karin and Demers, Alan J and Spreitzer, Mike J and Hauser, Carl Howard},
  journal={SIGOPS Operating Systems Review (OSR)},
  volume={29},
  number={5},
  pages={172--182},
  year={1995},
  publisher={ACM}
}

@inproceedings{lee2015implementing,
  title={Implementing linearizability at large scale and low latency},
  author={Lee, Collin and Park, Seo Jin and Kejriwal, Ankita and Matsushita, Satoshi and Ousterhout, John},
  booktitle={Symposium on Operating Systems Principles (SOSP)},
  pages={71--86},
  year={2015},
  publisher={ACM}
}

@inproceedings{perkins2015simba,
  title={Simba: Tunable end-to-end data consistency for mobile apps},
  author={Perkins, Dorian and Agrawal, Nitin and Aranya, Akshat and Yu, Curtis and Go, Younghwan and Madhyastha, Harsha V and Ungureanu, Cristian},
    booktitle={European Conf. on Computer Systems (EuroSys)},
  pages={1--16},
  year={2015},
  organization={ACM}
}

@inproceedings{burckhardt2012cloud,
  title={Cloud types for eventual consistency},
  author={Burckhardt, Sebastian and F{\"a}hndrich, Manuel and Leijen, Daan and Wood, Benjamin P},
  booktitle={European Conf. on Object-Oriented Programming (ECOOP)},
  pages={283--307},
  year={2012},
  organization={Springer}
}

@inproceedings{terry1994session,
  title={Session guarantees for weakly consistent replicated data},
  author={Terry, Douglas B and Demers, Alan J and Petersen, Karin and Spreitzer, Mike J and Theimer, Marvin M and Welch, Brent B},
  booktitle={Int. Conf. on Parallel and Distributed Information Systems (ICPADS)},
  pages={140--149},
  year={1994},
  organization={IEEE}
}

@article{vogels2009eventually,
  title={Eventually consistent},
  author={Vogels, Werner},
  journal={Communications of the ACM},
  volume={52},
  number={1},
  pages={40--44},
  year={2009},
  publisher={ACM}
}

@article{sivaramakrishnan2015declarative,
  title={Declarative programming over eventually consistent data stores},
  author={Sivaramakrishnan, Krishnamoorthy C and Kaki, Gowtham and Jagannathan, Suresh},
  journal={SIGPLAN Notices},
  volume={50},
  number={6},
  pages={413--424},
  year={2015},
  publisher={ACM}
}

@inproceedings{mehdi2017can,
  title={I $\{$Can’t$\}$ Believe $\{$It’s$\}$ Not Causal! Scalable Causal Consistency with No Slowdown Cascades},
  author={Mehdi, Syed Akbar and Littley, Cody and Crooks, Natacha and Alvisi, Lorenzo and Bronson, Nathan and Lloyd, Wyatt},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  pages={453--468},
  year={2017},
  organization={USENIX Association}
}

@inproceedings{li2014automating,
  title={Automating the choice of consistency levels in replicated systems},
  author={Li, Cheng and Leit{\~a}o, Jo{\~a}o and Clement, Allen and Pregui{\c{c}}a, Nuno and Rodrigues, Rodrigo and Vafeiadis, Viktor},
  booktitle={Annual Technical Conf. (ATC)},
  pages={281--292},
  year={2014},
  organization={USENIX Association}
}

@inproceedings{milano2018mixt,
  title={MixT: a language for mixing consistency in geodistributed transactions},
  author={Milano, Mae and Myers, Andrew C},
  booktitle={SIGPLAN Conf. on Programming Language Design and Implementation (PLDI)},
  pages={226--241},
  year={2018},
  organization={ACM}
}

@inproceedings{lin2021don,
  title={Don't look back, look into the future: Prescient data partitioning and migration for deterministic database systems},
  author={Lin, Yu-Shan and Tsai, Ching and Lin, Tz-Yu and Chang, Yun-Sheng and Wu, Shan-Hung},
  booktitle={Int. Conf. on Management of Data (SIGMOD)},
  pages={1156--1168},
  year={2021},
  organization={ACM}
}

@book{kleinrock1974queueing,
  title={Queueing systems: theory},
  author={Kleinrock, Leonard},
  volume={2},
  year={1974},
  publisher={wiley}
}

@inproceedings{lin2016towards,
  title={Towards a non-2pc transaction management in distributed database systems},
  author={Lin, Qian and Chang, Pengfei and Chen, Gang and Ooi, Beng Chin and Tan, Kian-Lee and Wang, Zhengkui},
  booktitle={Int. Conf. on Management of Data (SIGMOD)},
  pages={1659--1674},
  year={2016},
  organization={ACM}
}

@article{taft2020cockroachdb,
  title={CockroachDB: The Resilient Geo-Distributed SQL Database},
  author={Taft, Rebecca and Sharif, Irfan and Matei, Andrei and VanBenschoten, Nathan and Lewis, Jordan and Grieger, Tobias and Niemi, Kai and Woods, Andy and Birzin, Anne and Poss, Raphael and Bardea, Paul and Ranade, Amruta and Darnell, Ben and Gruneir, Bram and Jaffray, Justin and Zhang, Lucy and Mattis, Peter},
  journal={Int. Conf. on Management of Data (SIGMOD)},
  pages = {1493–1509},
  year={2020},
  organization={ACM}
}

@inproceedings{ghemawat2003google,
  title={The Google File System},
  author={Ghemawat, Sanjay and Gobioff, Howard and Leung, Shun-Tak},
booktitle = {Symposium on Operating Systems Principles (SOSP)},
  year={2003},
  organization={ACM}
}

@inproceedings{weil2006ceph,
  title={Ceph: A Scalable, High-Performance Distributed File System},
  author={Weil, Sage A. and Brandt, Scott A. and Miller, Ethan L. and Long, Darrell D. E. and Maltzahn, Carlos},
  booktitle={Symposium on Operating Systems Design and Implementation (OSDI)},
  year={2006},
  organization={Usenix Association}
}

@inproceedings{nishtala2013scaling,
  title={Scaling Memcache at Facebook},
  author={Nishtala, Rajesh and Fugal, Hans and Grimm, Steven and others},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  year={2013},
  organization={Usenix Association}
}

@article{wang2025ballast,
  title={BALLAST: Bandit-Assisted Learning for Latency-Aware Stable Timeouts in Raft},
  author={Wang, Qizhi},
  journal={arXiv preprint arXiv:2512.21165},
  year={2025}
}

@article{li2025flexim,
  title={FlexIM: efficient and verifiable index management in Blockchain},
  author={Li, Binhong and Lin, Licheng and Zhang, Shijie and Xu, Jianliang and Xiao, Jiang and Li, Bo and Jin, Hai},
  journal={IEEE Transactions on Knowledge and Data Engineering},
  year={2025},
  publisher={IEEE}
}

@article{zhang2024morphdag,
  title={MorphDAG: A workload-aware elastic DAG-based blockchain},
  author={Zhang, Shijie and Xiao, Jiang and Wu, Enping and Cheng, Feng and Li, Bo and Wang, Wei and Jin, Hai},
  journal={IEEE Transactions on Knowledge and Data Engineering},
  volume={36},
  number={10},
  pages={5249--5264},
  year={2024},
  publisher={IEEE}
}

@inproceedings{tennage2023quepaxa,
author = {Tennage, Pasindu and Basescu, Cristina and Kokoris-Kogias, Lefteris and Syta, Ewa and Jovanovic, Philipp and Estrada-Galinanes, Vero and Ford, Bryan},
title = {QuePaxa: Escaping the tyranny of timeouts in consensus},
booktitle = {Symposium on Operating Systems Principles (SOSP)},
pages = {281–297},
year = {2023},
organization={ACM}
}

@article{kingsbury2021elle,
  author  = {Kyle Kingsbury and Peter Alvaro},
  title   = {Elle: Inferring Isolation Anomalies from Experimental Observations},
  journal = {Proceedings of the VLDB Endowment},
  volume  = {14},
  number  = {12},
  pages   = {2683--2696},
  year    = {2021}
}

@inproceedings{hu2026lemonshark,
  title={Lemonshark: Asynchronous $\{$DAG-BFT$\}$ With Early Finality},
  author={Hu, Michael Yiqing and Yan, Alvin Hong Yao and Yang, Yihan and Liu, Xiang and Li, Jialin},
  booktitle={Symposium on Networked Systems Design and Implementation (NSDI)},
  pages={469--492},
  year={2026},
  organization={USENIX Association}
}

@article{putnik2026herring,
  title={Herring: Parallel Batch-Order-Fairness on DAG-based Blockchain Consensus},
  author={Putnik, Marko and Decouchant, J{\'e}r{\'e}mie},
  journal={arXiv preprint arXiv:2605.23648},
  year={2026}
}
```

---

## `_learning.bib` (modified)

7 entries moved unchanged to `_framework.bib` (DEC-79), because the rewrite newly cites them; nothing else changed. This folder's copy now differs from the master copy by those entries.

### `_learning.bib`, change 1 of 6

Original lines 312–319 removed; nothing replaces them (between lines 311 and 312 of the final file).

**Original**

```bibtex
@article{blanchard2017machine,
  title={Machine learning with adversaries: Byzantine tolerant gradient descent},
  author={Blanchard, Peva and El Mhamdi, El Mahdi and Guerraoui, Rachid and Stainer, Julien},
  journal={Advances in neural information processing systems (NeurIPS)},
  volume={30},
  year={2017}
}

```

### `_learning.bib`, change 2 of 6

Original lines 382–390 removed; nothing replaces them (between lines 373 and 374 of the final file).

**Original**

```bibtex
@incollection{mao2019learning,
  title={Learning scheduling algorithms for data processing clusters},
  author={Mao, Hongzi and Schwarzkopf, Malte and Venkatakrishnan, Shaileshh Bojja and Meng, Zili and Alizadeh, Mohammad},
  booktitle={Conf of the Special Interest Group on Data Communication (SIGCOMM)},
  pages={270--288},
  year={2019},
  organization={ACM}
}

```

### `_learning.bib`, change 3 of 6

Original lines 424–431 removed; nothing replaces them (between lines 406 and 407 of the final file).

**Original**

```bibtex
@inproceedings{yin2018byzantine,
  title={Byzantine-robust distributed learning: Towards optimal statistical rates},
  author={Yin, Dong and Chen, Yudong and Kannan, Ramchandran and Bartlett, Peter},
  booktitle={Int. Confe. on Machine Learning (ICML)},
  pages={5650--5659},
  year={2018}
}

```

### `_learning.bib`, change 4 of 6

Original lines 551–567 removed; nothing replaces them (between lines 525 and 526 of the final file).

**Original**

```bibtex
@inproceedings{chen2024blockagents,
  title={Blockagents: Towards byzantine-robust llm-based multi-agent coordination via blockchain},
  author={Chen, Bei and Li, Gaolei and Lin, Xi and Wang, Zheng and Li, Jianhua},
  booktitle={Turing Award Celebration Conf.},
  pages={187--192},
  year={2024},
  organization={ACM}
}

@article{luo2025weighted,
  title={A weighted byzantine fault tolerance consensus driven trusted multiple large language models network},
  author={Luo, Haoxiang and Sun, Gang and Liu, Yinqiu and Zhao, Dongcheng and Niyato, Dusit and Yu, Hongfang and Dustdar, Schahram},
  journal={Transactions on Cognitive Communications and Networking},
  year={2025},
  publisher={IEEE}
}

```

### `_learning.bib`, change 5 of 6

Original lines 637–643 removed; nothing replaces them (between lines 594 and 595 of the final file).

**Original**

```bibtex
@article{jo2025byzantine,
  title={Byzantine-Robust Decentralized Coordination of LLM Agents},
  author={Jo, Yongrae and Park, Chanik},
  journal={arXiv preprint arXiv:2507.14928},
  year={2025}
}

```

### `_learning.bib`, change 6 of 6

Original lines 673–680 removed; nothing replaces them (between lines 623 and 624 of the final file).

**Original**

```bibtex
@inproceedings{smit2024should,
  title={Should we be going MAD? A Look at Multi-Agent Debate Strategies for LLMs},
  author={Smit, Andries Petrus and Grinsztajn, Nathan and Duckworth, Paul and Barrett, Thomas D and Pretorius, Arnu},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  pages={45883--45905},
  year={2024}
}

```

### Final state of `_learning.bib`

```bibtex
@inproceedings{hilprecht2020learning,
  title={Learning a partitioning advisor for cloud databases},
  author={Hilprecht, Benjamin and Binnig, Carsten and R{\"o}hm, Uwe},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={143--157},
  year={2020},
  organization={ACM}
}

@article{parchas2020fast,
  title={Fast and effective distribution-key recommendation for amazon redshift},
  author={Parchas, Panos and Naamad, Yonatan and Van Bouwel, Peter and Faloutsos, Christos and Petropoulos, Michalis},
  journal={Proc. of the VLDB Endowment},
  volume={13},
  number={12},
  pages={2411--2423},
  year={2020},
  publisher={VLDB Endowment}
}

@article{zhou2023grep,
  title={Grep: A Graph Learning Based Database Partitioning System},
  author={Zhou, Xuanhe and Li, Guoliang and Feng, Jianhua and Liu, Luyang and Guo, Wei},
  journal={Proc. of the ACM on Management of Data},
  volume={1},
  number={1},
  pages={1--24},
  year={2023},
  publisher={ACM}
}

@inproceedings{rzadca2020autopilot,
  title={Autopilot: workload autoscaling at Google},
  author={Rzadca, Krzysztof and Findeisen, Pawel and Swiderski, Jacek and Zych, Przemyslaw and Broniek, Przemyslaw and Kusmierek, Jarek and Nowak, Pawel and Strack, Beata and Witusowski, Piotr and Hand, Steven and others},
  booktitle={Proc. of the European Conf. on Computer Systems (EuroSys},
  pages={1--16},
  year={2020}
}

@article{golovin2023smartchoices,
  title={SmartChoices: Augmenting Software with Learned Implementations},
  author={Golovin, Daniel and Bartok, Gabor and Chen, Eric and Donahue, Emily and Huang, Tzu-Kuo and Kokiopoulou, Efi and Qin, Ruoyan and Sarda, Nikhil and Sybrandt, Justin and Tjeng, Vincent},
  journal={arXiv preprint arXiv:2304.13033},
  year={2023}
}

@inproceedings{marcus2018nashdb,
  title={NashDB: an end-to-end economic method for elastic database fragmentation, replication, and provisioning},
  author={Marcus, Ryan and Papaemmanouil, Olga and Semenova, Sofiya and Garber, Solomon},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={1253--1267},
  year={2018}
}

@inproceedings{quamar2013sword,
  title={SWORD: scalable workload-aware data placement for transactional workloads},
  author={Quamar, Abdul and Kumar, K Ashwin and Deshpande, Amol},
  booktitle={Int. Conf. on extending database technology (EDBT)},
  pages={430--441},
  year={2013}
}

@article{kabiljo2017social,
  title={Social hash partitioner: a scalable distributed hypergraph partitioner},
  author={Kabiljo, Igor and Karrer, Brian and Pundir, Mayank and Pupyrev, Sergey and Shalita, Alon},
  journal={Proc. of the VLDB Endowment},
  volume={10},
  number={11},
  pages={1418--1429},
  year={2017},
  publisher={VLDB Endowment}
}

@inproceedings{gupta2017cooperative,
  title={Cooperative multi-agent control using deep reinforcement learning},
  author={Gupta, Jayesh K and Egorov, Maxim and Kochenderfer, Mykel},
  booktitle={Autonomous Agents and Multiagent Systems workshop (AAMAS)},
  pages={66--83},
  year={2017},
  organization={Springer}
}

@inproceedings{dowling2004self,
  title={Self-managed decentralised systems using K-components and collaborative reinforcement learning},
  author={Dowling, Jim and Cahill, Vinny},
  booktitle={SIGSOFT Workshop on Self-managed Systems},
  pages={39--43},
  year={2004},
  organization={ACM}
}

@inproceedings{matignon2007hysteretic,
  title={Hysteretic q-learning: an algorithm for decentralized reinforcement learning in cooperative multi-agent teams},
  author={Matignon, La{\"e}titia and Laurent, Guillaume J and Le Fort-Piat, Nadine},
  booktitle={IEEE/RSJ Int. Conf. on Intelligent Robots and Systems},
  pages={64--69},
  year={2007},
  organization={IEEE}
}

@article{zhou2015survey,
  title={A survey on contextual multi-armed bandits},
  author={Zhou, Li},
  journal={arXiv preprint arXiv:1508.03326},
  year={2015}
}

@article{agrawal2017near,
  title={Near-optimal regret bounds for thompson sampling},
  author={Agrawal, Shipra and Goyal, Navin},
  journal={Journal of the ACM (JACM)},
  volume={64},
  number={5},
  pages={1--24},
  year={2017},
  publisher={ACM}
}

@article{chapelle2011empirical,
  title={An empirical evaluation of thompson sampling},
  author={Chapelle, Olivier and Li, Lihong},
  journal={Advances in neural information processing systems},
  volume={24},
  year={2011}
}

@article{thompson1933likelihood,
  title={On the likelihood that one unknown probability exceeds another in view of the evidence of two samples},
  author={Thompson, William R},
  journal={Biometrika},
  volume={25},
  number={3-4},
  pages={285--294},
  year={1933},
  publisher={Oxford University Press}
}

@article{breiman2001random,
  title={Random forests},
  author={Breiman, Leo},
  journal={Machine learning},
  volume={45},
  pages={5--32},
  year={2001},
  publisher={Springer}
}

@article{abu2020learned,
  title={Learned indexes for a google-scale disk-based database},
  author={Abu-Libdeh, Hussam and Alt{\i}nb{\"u}ken, Deniz and Beutel, Alex and Chi, Ed H and Doshi, Lyric and Kraska, Tim and Ly, Andy and Olston, Christopher and others},
  journal={arXiv preprint arXiv:2012.12501},
  year={2020}
}

@inproceedings{negi2021steering,
  title={Steering query optimizers: A practical take on big data workloads},
  author={Negi, Parimarjan and Interlandi, Matteo and Marcus, Ryan and Alizadeh, Mohammad and Kraska, Tim and Friedman, Marc and Jindal, Alekh},
  booktitle={ACM SIGMOD Int. Conf. on Management of data},
  pages={2557--2569},
  year={2021},
  organization={ACM}
}

@article{auer2002using,
  title={Using confidence bounds for exploitation-exploration trade-offs},
  author={Auer, Peter},
  journal={Journal of Machine Learning Research},
  volume={3},
  number={Nov},
  pages={397--422},
  year={2002}
}

@article{besbes2014stochastic,
  title={Stochastic multi-armed-bandit problem with non-stationary rewards},
  author={Besbes, Omar and Gur, Yonatan and Zeevi, Assaf},
  journal={Advances in neural information processing systems},
  volume={27},
  year={2014}
}

@article{serafini2016clay,
  title={Clay: fine-grained adaptive partitioning for general database schemas},
  author={Serafini, Marco and Taft, Rebecca and Elmore, Aaron J and Pavlo, Andrew and Aboulnaga, Ashraf and Stonebraker, Michael},
  journal={Proc. of the VLDB Endowment},
  volume={10},
  number={4},
  pages={445--456},
  year={2016},
  publisher={VLDB Endowment}
}

@inproceedings{mehta2023towards,
  title={Towards Adaptive Fault-Tolerant Sharded Databases (Extended Abstracts)},
  author={Mehta, Bhavana and A, Neelesh C.  and Iyer, Prashanth S.  and Amiri, Mohammad Javad  and Loo, Boon Thau  and Marcus, Ryan},
  booktitle ={Workshop on Applied AI for Database Systems and Applications (AIDB)},
  year={2023},
  publisher={CEUR-WS.org},
}

@article{li2022applications,
  title={Applications of multi-agent reinforcement learning in future internet: A comprehensive survey},
  author={Li, Tianxu and Zhu, Kun and Luong, Nguyen Cong and Niyato, Dusit and Wu, Qihui and Zhang, Yang and Chen, Bing},
  journal={IEEE Communications Surveys and Tutorials},
  volume={24},
  number={2},
  pages={1240--1279},
  year={2022},
  publisher={IEEE}
}

@inproceedings{tan1993multi,
  title={Multi-agent reinforcement learning: Independent vs. cooperative agents},
  author={Tan, Ming},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  pages={330--337},
  year={1993}
}

@inproceedings{karypis1999multilevel,
  title={Multilevel k-way hypergraph partitioning},
  author={Karypis, George and Kumar, Vipin},
  booktitle={Design Automation conf. (DAC)},
  pages={343--348},
  year={1999},
  organization={ACM/IEEE}
}

@article{kipf2016semi,
  title={Semi-supervised classification with graph convolutional networks},
  author={Kipf, Thomas N and Welling, Max},
  journal={arXiv preprint arXiv:1609.02907},
  year={2016}
}

@inproceedings{rosenfeld2020certified,
  title={Certified robustness to label-flipping attacks via randomized smoothing},
  author={Rosenfeld, Elan and Winston, Ezra and Ravikumar, Pradeep and Kolter, Zico},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  pages={8230--8241},
  year={2020},
  organization={PMLR}
}

@inproceedings{mnih2016asynchronous,
  title={Asynchronous methods for deep reinforcement learning},
  author={Mnih, Volodymyr and Badia, Adria Puigdomenech and Mirza, Mehdi and Graves, Alex and Lillicrap, Timothy and Harley, Tim and Silver, David and Kavukcuoglu, Koray},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  pages={1928--1937},
  year={2016},
  organization={PMLR}
}

@inproceedings{allouah2023robust,
  title={Robust Distributed Learning: Tight Error Bounds and Breakdown Point under Data Heterogeneity},
  author={Allouah, Youssef and Guerraoui, Rachid and Gupta, Nirupam and Pinot, Rafael and Rizk, Geovani},
  booktitle={Conf. on Neural Information Processing Systems (NeurIPS)},
  year={2023}
}

@inproceedings{allen2020byzantine,
  title={Byzantine-Resilient Non-Convex Stochastic Gradient Descent},
  author={Allen-Zhu, Zeyuan and Ebrahimianghazani, Faeze and Li, Jerry and Alistarh, Dan},
  booktitle={Int. Conf. on Learning Representations (ICLR)},
  year={2020}
}

@article{baruch2019little,
  title={A little is enough: Circumventing defenses for distributed learning},
  author={Baruch, Gilad and Baruch, Moran and Goldberg, Yoav},
  journal={Advances in Neural Information Processing Systems},
  volume={32},
  year={2019}
}

@inproceedings{guerraoui2018hidden,
  title={The hidden vulnerability of distributed learning in byzantium},
  author={Guerraoui, Rachid and Rouault, S{\'e}bastien and others},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  pages={3521--3530},
  year={2018},
  organization={PMLR}
}

@inproceedings{farhadkhani2022byzantine,
  title={Byzantine machine learning made easy by resilient averaging of momentums},
  author={Farhadkhani, Sadegh and Guerraoui, Rachid and Gupta, Nirupam and Pinot, Rafael and Stephan, John},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  pages={6246--6283},
  year={2022},
  organization={PMLR}
}

@inproceedings{karimireddy2021learning,
  title={Learning from history for byzantine robust optimization},
  author={Karimireddy, Sai Praneeth and He, Lie and Jaggi, Martin},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  pages={5311--5319},
  year={2021},
  organization={PMLR}
}

@article{guerraoui2023byzantine,
  title={Byzantine machine learning: A primer},
  author={Guerraoui, Rachid and Gupta, Nirupam and Pinot, Rafael},
  journal={ACM Computing Surveys},
  year={2023},
  publisher={ACM}
}


@article{blanchard2017byzantine,
  title={Byzantine-tolerant machine learning},
  author={Blanchard, Peva and Mhamdi, El Mahdi El and Guerraoui, Rachid and Stainer, Julien},
  journal={arXiv preprint arXiv:1703.02757},
  year={2017}
}

@inproceedings{blanchard2017brief,
  title={Brief announcement: Byzantine-tolerant machine learning},
  author={Blanchard, Peva and El Mhamdi, El Mahdi and Guerraoui, Rachid and Stainer, Julien},
  booktitle={Symposium on Principles of Distributed Computing (PODC)},
  pages={455--457},
  year={2017}
}

@inproceedings{el2017robustness,
  title={On The Robustness of a Neural Network},
  author={El Mhamdi, El Mahdi and Guerraoui, Rachid and Rouault, S{\'e}bastien Louis Alexandre},
  booktitle={Symposium on Reliable Distributed Systems (SRDS)},
  pages={84--93},
  year={2017}
}

@inproceedings{damaskinos2018asynchronous,
  title={Asynchronous Byzantine machine learning (the case of SGD)},
  author={Damaskinos, Georgios and Guerraoui, Rachid and Patra, Rhicheek and Taziki, Mahsa and others},
  booktitle={Int Conf on Machine Learning (ICML)},
  pages={1145--1154},
  year={2018},
  organization={PMLR}
}

@article{guo2021byzantine,
  title={Byzantine-resilient decentralized stochastic gradient descent},
  author={Guo, Shangwei and Zhang, Tianwei and Yu, Han and Xie, Xiaofei and Ma, Lei and Xiang, Tao and Liu, Yang},
  journal={IEEE Transactions on Circuits and Systems for Video Technology},
  volume={32},
  number={6},
  pages={4096--4106},
  year={2021},
  publisher={IEEE}
}

@article{damaskinos2019aggregathor,
  title={Aggregathor: Byzantine machine learning via robust gradient aggregation},
  author={Damaskinos, Georgios and El-Mhamdi, El-Mahdi and Guerraoui, Rachid and Guirguis, Arsany and Rouault, S{\'e}bastien},
  journal={Machine Learning and Systems (MLSys)},
  volume={1},
  pages={81--106},
  year={2019}
}


@inproceedings{marcus2021bao,
  title={Bao: Making learned query optimization practical},
  author={Marcus, Ryan and Negi, Parimarjan and Mao, Hongzi and Tatbul, Nesime and Alizadeh, Mohammad and Kraska, Tim},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  pages={1275--1288},
  year={2021},
  organization={ACM}
}

@inproceedings{cen2020learned,
  title={Learned garbage collection},
  author={Cen, Lujing and Marcus, Ryan and Mao, Hongzi and Gottschlich, Justin and Alizadeh, Mohammad and Kraska, Tim},
  booktitle={SIGPLAN Int. Workshop on Machine Learning and Programming Languages (MAPL)},
  pages={38--44},
  year={2020},
  organization={ACM}
}

@inproceedings{cohen2019certified,
  title={Certified adversarial robustness via randomized smoothing},
  author={Cohen, Jeremy and Rosenfeld, Elan and Kolter, Zico},
  booktitle={Int. Conf. on machine learning},
  pages={1310--1320},
  year={2019},
}

@inproceedings{biggio2012poisoning,
  title={Poisoning attacks against support vector machines},
  author={Biggio, Battista and Nelson, B and Laskov, P and others},
  booktitle={Int. Confe. on Machine Learning (ICML)},
  pages={1807--1814},
  year={2012}
}

@inproceedings{koh2017understanding,
  title={Understanding black-box predictions via influence functions},
  author={Koh, Pang Wei and Liang, Percy},
  booktitle={Int. Confe. on Machine Learning (ICML)},
  pages={1885--1894},
  year={2017}
}

@inproceedings{kaufmann2012thompson,
  title={Thompson sampling: An asymptotically optimal finite-time analysis},
  author={Kaufmann, Emilie and Korda, Nathaniel and Munos, R{\'e}mi},
  booktitle={Int. Confe. on Algorithmic Learning Theory},
  pages={199--213},
  year={2012},
  organization={Springer}
}

@article{schroth2024sensitivity,
  title={Sensitivity curve maximization: Attacking robust aggregators in distributed learning},
  author={Schroth, Christian A and Vlaski, Stefan and Zoubir, Abdelhak M},
  journal={arXiv preprint arXiv:2412.17740},
  year={2024}
}

@article{guerraoui2024byzantine,
  title={Byzantine machine learning: A primer},
  author={Guerraoui, Rachid and Gupta, Nirupam and Pinot, Rafael},
  journal={ACM Computing Surveys},
  volume={56},
  number={7},
  pages={1--39},
  year={2024},
  publisher={ACM New York, NY}
}

@inproceedings{sahoo2022distributed,
  title={Distributed online optimization with Byzantine adversarial agents},
  author={Sahoo, Sourav and Gokhale, Anand and Kalaimani, Rachel Kalpana},
  booktitle={American Control Conf. (ACC)},
  pages={222--227},
  year={2022},
  organization={IEEE}
}

@inproceedings{vlaski2022robust,
  title={Robust and efficient aggregation for distributed learning},
  author={Vlaski, Stefan and Schroth, Christian and Muma, Michael and Zoubir, Abdelhak M},
  booktitle={European Signal Processing Conf. (EUSIPCO)},
  pages={817--821},
  year={2022},
  organization={IEEE}
}

@inproceedings{schroth2023robust,
  title={Robust M-estimation based distributed expectation maximization algorithm with robust aggregation},
  author={Schroth, Christian A and Vlaski, Stefan and Zoubir, Abdelhak M},
  booktitle={Int. Conf. on Acoustics, Speech and Signal Processing (ICASSP)},
  pages={1--5},
  year={2023},
  organization={IEEE}
}

@article{dong2020adversarial,
  title={Adversarial distributional training for robust deep learning},
  author={Dong, Yinpeng and Deng, Zhijie and Pang, Tianyu and Zhu, Jun and Su, Hang},
  journal={Advances in neural information processing systems (NeurIPS},
  volume={33},
  pages={8270--8283},
  year={2020}
}

@article{liu2022distributionally,
  title={Distributionally robust learning with stable adversarial training},
  author={Liu, Jiashuo and Shen, Zheyan and Cui, Peng and Zhou, Linjun and Kuang, Kun and Li, Bo},
  journal={IEEE Transactions on Knowledge and Data Engineering (TKDE)},
  volume={35},
  number={11},
  pages={11288--11300},
  year={2022},
  publisher={IEEE}
}

@inproceedings{zhang2022distributed,
  title={Distributed adversarial training to robustify deep neural networks at scale},
  author={Zhang, Gaoyuan and Lu, Songtao and Zhang, Yihua and Chen, Xiangyi and Chen, Pin-Yu and Fan, Quanfu and Martie, Lee and Horesh, Lior and Hong, Mingyi and Liu, Sijia},
  booktitle={Uncertainty in artificial intelligence},
  pages={2353--2363},
  year={2022},
  organization={PMLR}
}

@inproceedings{tao2025learned,
  title={Learned Offline Query Planning via Bayesian Optimization},
  author={Tao, Jeffrey and Maus, Natalie and Jones, Haydn and Zeng, Yimeng and Gardner, Jacob R and Marcus, Ryan},
  booktitle={SIGMOD Int. Conf. on Management of Data},
  volume={3},
  number={3},
  pages={1--29},
  year={2025},
  organization={ACM}
}

@article{tian2023evil,
  title={Evil geniuses: Delving into the safety of llm-based agents},
  author={Tian, Yu and Yang, Xiao and Zhang, Jingyuan and Dong, Yinpeng and Su, Hang},
  journal={arXiv preprint arXiv:2311.11855},
  year={2023}
}

@article{souri2022sleeper,
  title={Sleeper agent: Scalable hidden trigger backdoors for neural networks trained from scratch},
  author={Souri, Hossein and Fowl, Liam and Chellappa, Rama and Goldblum, Micah and Goldstein, Tom},
  journal={Advances in Neural Information Processing Systems},
  volume={35},
  pages={19165--19178},
  year={2022}
}

@article{yang2024watch,
  title={Watch out for your agents! investigating backdoor threats to llm-based agents},
  author={Yang, Wenkai and Bi, Xiaohan and Lin, Yankai and Chen, Sishuo and Zhou, Jie and Sun, Xu},
  journal={Advances in Neural Information Processing Systems (NeurIPS)},
  volume={37},
  pages={100938--100964},
  year={2024}
}

@article{ding2024easy2hard,
  title={Easy2Hard-bench: Standardized difficulty labels for profiling LLM performance and generalization},
  author={Ding, Mucong and Deng, Chenghao and Choo, Jocelyn and Wu, Zichu and Agrawal, Aakriti and Schwarzschild, Avi and Zhou, Tianyi and Goldstein, Tom and Langford, John and Anandkumar, Anima and others},
  journal={Advances in Neural Information Processing Systems (NeurIPS)},
  volume={37},
  pages={44323--44365},
  year={2024}
}

@article{zhou2024larger,
  title={Larger and more instructable language models become less reliable},
  author={Zhou, Lexin and Schellaert, Wout and Mart{\'\i}nez-Plumed, Fernando and Moros-Daval, Yael and Ferri, C{\`e}sar and Hern{\'a}ndez-Orallo, Jos{\'e}},
  journal={Nature},
  volume={634},
  number={8032},
  pages={61--68},
  year={2024},
  publisher={Nature Publishing Group}
}

@article{lu2024merge,
  title={Merge, ensemble, and cooperate! a survey on collaborative strategies in the era of large language models},
  author={Lu, Jinliang and Pang, Ziliang and Xiao, Min and Zhu, Yaochen and Xia, Rui and Zhang, Jiajun},
  journal={arXiv preprint arXiv:2407.06089},
  year={2024}
}

@inproceedings{owens2025multi,
  title={Multi-LLM Debiasing Framework},
  author={Owens, Deonna M and Rossi, Ryan and Kim, Sungchul and Yu, Tong and Dernoncourt, Franck and Chen, Xiang and Zhang, Ruiyi and Gu, Jiuxiang and Deilamsalehy, Hanieh and Lipka, Nedim},
  booktitle={Int. Conf. on Recent Advances in Natural Language Processing-Natural Language Processing in the Generative AI Era},
  pages={843--853},
  year={2025}
}

@inproceedings{feng2024don,
  title={Don’t hallucinate, abstain: Identifying llm knowledge gaps via multi-llm collaboration},
  author={Feng, Shangbin and Shi, Weijia and Wang, Yike and Ding, Wenxuan and Balachandran, Vidhisha and Tsvetkov, Yulia},
  booktitle={Annual Meeting of the Association for Computational Linguistics (ACL)},
  pages={14664--14690},
  year={2024}
}

@article{wang2025wireless,
  title={Wireless hallucination in generative ai-enabled communications: Concepts, issues, and solutions},
  author={Wang, Xudong and Wang, Jiacheng and Feng, Lei and Niyato, Dusit and Zhang, Ruichen and Kang, Jiawen and Xiong, Zehui and Du, Hongyang and Mao, Shiwen},
  journal={arXiv preprint arXiv:2503.06149},
  year={2025}
}

@article{dahl2024large,
  title={Large legal fictions: Profiling legal hallucinations in large language models},
  author={Dahl, Matthew and Magesh, Varun and Suzgun, Mirac and Ho, Daniel E},
  journal={Journal of Legal Analysis},
  volume={16},
  number={1},
  pages={64--93},
  year={2024},
  publisher={Oxford University Press UK}
}

@inproceedings{bang2025hallulens,
  title={Hallulens: Llm hallucination benchmark},
  author={Bang, Yejin and Ji, Ziwei and Schelten, Alan and Hartshorn, Anthony and Fowler, Tara and Zhang, Cheng and Cancedda, Nicola and Fung, Pascale},
  booktitle={Annual Meeting of the Association for Computational Linguistics (ACL)},
  pages={24128--24156},
  year={2025}
}

@article{zhaosurvey,
  title={A Survey of Recent Backdoor Attacks and Defenses in Large Language Models},
  author={Zhao, Shuai and Jia, Meihuizi and Guo, Zhongliang and Gan, Leilei and XU, XIAOYU and Wu, Xiaobao and Fu, Jie and Yichao, Feng and Pan, Fengjun and Luu, Anh Tuan},
  journal={Transactions on Machine Learning Research}
}

@inproceedings{yu2025survey,
  title={A survey on trustworthy llm agents: Threats and countermeasures},
  author={Yu, Miao and Meng, Fanci and Zhou, Xinyun and Wang, Shilong and Mao, Junyuan and Pan, Linsey and Chen, Tianlong and Wang, Kun and Li, Xinfeng and Zhang, Yongfeng and others},
  booktitle={Conf. on Knowledge Discovery and Data Mining (SIGKDD)},
  pages={6216--6226},
  year={2025},
  organization={ACM}
}

@inproceedings{du2024improving,
  title={Improving factuality and reasoning in language models through multiagent debate},
  author={Du, Yilun and Li, Shuang and Torralba, Antonio and Tenenbaum, Joshua B and Mordatch, Igor},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  year={2024}
}

@article{gao2023human,
  title={Human-like summarization evaluation with chatgpt},
  author={Gao, Mingqi and Ruan, Jie and Sun, Renliang and Yin, Xunjian and Yang, Shiping and Wan, Xiaojun},
  journal={arXiv preprint arXiv:2304.02554},
  year={2023}
}

@article{yan2025beyond,
  title={Beyond self-talk: A communication-centric survey of llm-based multi-agent systems},
  author={Yan, Bingyu and Zhou, Zhibo and Zhang, Litian and Zhang, Lian and Zhou, Ziyi and Miao, Dezhuang and Li, Zhoujun and Li, Chaozhuo and Zhang, Xiaoming},
  journal={arXiv preprint arXiv:2502.14321},
  year={2025}
}

@article{feng2025one,
  title={When one llm drools, multi-llm collaboration rules},
  author={Feng, Shangbin and Ding, Wenxuan and Liu, Alisa and Wang, Zifeng and Shi, Weijia and Wang, Yike and Shen, Zejiang and Han, Xiaochuang and Lang, Hunter and Lee, Chen-Yu and others},
  journal={arXiv preprint arXiv:2502.04506},
  year={2025}
}

@inproceedings{guo2024large,
  title={Large Language Model based Multi-Agents: A Survey of Progress and Challenges.},
  author={Guo, T and Chen, X and Wang, Y and Chang, R and Pei, S and Chawla, NV and Wiest, O and Zhang, X},
  booktitle={Int. Joint Conf. on Artificial Intelligence (IJCAI)},
  year={2024},
}

@article{gupta2023chatgpt,
  title={From chatgpt to threatgpt: Impact of generative ai in cybersecurity and privacy},
  author={Gupta, Maanak and Akiri, CharanKumar and Aryal, Kshitiz and Parker, Eli and Praharaj, Lopamudra},
  journal={IEEE access},
  volume={11},
  pages={80218--80245},
  year={2023},
  publisher={IEEE}
}

@article{mozes2023use,
  title={Use of llms for illicit purposes: Threats, prevention measures, and vulnerabilities},
  author={Mozes, Maximilian and He, Xuanli and Kleinberg, Bennett and Griffin, Lewis D},
  journal={arXiv preprint arXiv:2308.12833},
  year={2023}
}

@article{liu2023trustworthy,
  title={Trustworthy llms: a survey and guideline for evaluating large language models' alignment},
  author={Liu, Yang and Yao, Yuanshun and Ton, Jean-Francois and Zhang, Xiaoying and Guo, Ruocheng and Cheng, Hao and Klochkov, Yegor and Taufiq, Muhammad Faaiz and Li, Hang},
  journal={arXiv preprint arXiv:2308.05374},
  year={2023}
}

@inproceedings{gehman2020realtoxicityprompts,
  title={Realtoxicityprompts: Evaluating neural toxic degeneration in language models},
  author={Gehman, Samuel and Gururangan, Suchin and Sap, Maarten and Choi, Yejin and Smith, Noah A},
  booktitle={Findings of the association for computational linguistics (EMNLP)},
  pages={3356--3369},
  year={2020}
}

@inproceedings{hartvigsen2022toxigen,
  title={Toxigen: A large-scale machine-generated dataset for adversarial and implicit hate speech detection},
  author={Hartvigsen, Thomas and Gabriel, Saadia and Palangi, Hamid and Sap, Maarten and Ray, Dipankar and Kamar, Ece},
  booktitle={Annual meeting of the association for computational linguistics (ACL)},
  pages={3309--3326},
  year={2022}
}

@inproceedings{lin2022truthfulqa,
  title={Truthfulqa: Measuring how models mimic human falsehoods},
  author={Lin, Stephanie and Hilton, Jacob and Evans, Owain},
  booktitle={Annual meeting of the association for computational linguistics (ACL)},
  pages={3214--3252},
  year={2022}
}

@article{zou2023universal,
  title={Universal and transferable adversarial attacks on aligned language models},
  author={Zou, Andy and Wang, Zifan and Carlini, Nicholas and Nasr, Milad and Kolter, J Zico and Fredrikson, Matt},
  journal={arXiv preprint arXiv:2307.15043},
  year={2023}
}

@inproceedings{li2023rain,
  title={RAIN: Your Language Models Can Align Themselves without Finetuning},
  author={Li, Yuhui and Wei, Fangyun and Zhao, Jinjing and Zhang, Chao and Zhang, Hongyang},
  booktitle={Int. Conf. on Learning Representations},
  year={2023}
}


@inproceedings{rajpurkar2016squad,
  title={Squad: 100,000+ questions for machine comprehension of text},
  author={Rajpurkar, Pranav and Zhang, Jian and Lopyrev, Konstantin and Liang, Percy},
  booktitle={Conf. on Empirical Methods in Natural Language Processing (EMNLP)},
  pages={2383--2392},
  year={2016}
}

@inproceedings{joshi2017triviaqa,
  title={Triviaqa: A large scale distantly supervised challenge dataset for reading comprehension},
  author={Joshi, Mandar and Choi, Eunsol and Weld, Daniel S and Zettlemoyer, Luke},
  booktitle={Annual Meeting of the Association for Computational Linguistics (ACL)},
  pages={1601--1611},
  year={2017}
}

@inproceedings{yang2018hotpotqa,
  title={HotpotQA: A dataset for diverse, explainable multi-hop question answering},
  author={Yang, Zhilin and Qi, Peng and Zhang, Saizheng and Bengio, Yoshua and Cohen, William and Salakhutdinov, Ruslan and Manning, Christopher D},
  booktitle={Conf. on Empirical Methods in Natural Language Processing (EMNLP)},
  pages={2369--2380},
  year={2018}
}

@article{kwiatkowski2019natural,
  title={Natural questions: a benchmark for question answering research},
  author={Kwiatkowski, Tom and Palomaki, Jennimaria and Redfield, Olivia and Collins, Michael and Parikh, Ankur and Alberti, Chris and Epstein, Danielle and Polosukhin, Illia and Devlin, Jacob and Lee, Kenton and others},
  journal={Transactions of the Association for Computational Linguistics (TACL)},
  volume={7},
  pages={453--466},
  year={2019}
}

@article{cobbe2021training,
  title={Training verifiers to solve math word problems},
  author={Cobbe, Karl and Kosaraju, Vineet and Bavarian, Mohammad and Chen, Mark and Jun, Heewoo and Kaiser, Lukasz and Plappert, Matthias and Tworek, Jerry and Hilton, Jacob and Nakano, Reiichiro and others},
  journal={arXiv preprint arXiv:2110.14168},
  year={2021}
}

@inproceedings{hendrycks2measuring,
  title={Measuring Mathematical Problem Solving With the MATH Dataset},
  author={Hendrycks, Dan and Burns, Collin and Kadavath, Saurav and Arora, Akul and Basart, Steven and Tang, Eric and Song, Dawn and Steinhardt, Jacob},
  booktitle={Conf. on Neural Information Processing Systems-Datasets and Benchmarks Track (NeurIPS)},
  year={2021}
}

@inproceedings{liu2021logiqa,
  title={LogiQA: a challenge dataset for machine reading comprehension with logical reasoning},
  author={Liu, Jian and Cui, Leyang and Liu, Hanmeng and Huang, Dandan and Wang, Yile and Zhang, Yue},
  booktitle={Int. Joint Conf. on Artificial Intelligence (IJCAI)},
  pages={3622--3628},
  year={2021}
}

@article{huang2024effibench,
  title={Effibench: Benchmarking the efficiency of automatically generated code},
  author={Huang, Dong and Qing, Yuhao and Shang, Weiyi and Cui, Heming and Zhang, Jie M},
  journal={Advances in Neural Information Processing Systems (NeurIPS)},
  volume={37},
  pages={11506--11544},
  year={2024}
}

@article{du2024mercury,
  title={Mercury: An efficiency benchmark for llm code synthesis},
  author={Du, Mingzhe and Luu, Anh Tuan and Ji, Bin and Ng, See-Kiong},
  journal={arXiv preprint arXiv:2402.07844},
  year={2024}
}

@article{liu2024evaluating,
  title={Evaluating language models for efficient code generation},
  author={Liu, Jiawei and Xie, Songrun and Wang, Junhao and Wei, Yuxiang and Ding, Yifeng and Zhang, Lingming},
  journal={arXiv preprint arXiv:2408.06450},
  year={2024}
}

@inproceedings{shypulalearning,
  title={Learning Performance-Improving Code Edits},
  author={Shypula, Alexander G and Madaan, Aman and Zeng, Yimeng and Alon, Uri and Gardner, Jacob R and Yang, Yiming and Hashemi, Milad and Neubig, Graham and Ranganathan, Parthasarathy and Bastani, Osbert and others},
  booktitle={Int. Conf. on Learning Representations (ICLR)},
  year={2024}
}

@article{peng2025coffe,
  title={Coffe: A code efficiency benchmark for code generation},
  author={Peng, Yun and Wan, Jun and Li, Yichen and Ren, Xiaoxue},
  journal={Proceedings of the ACM on Software Engineering (PACMSE)},
  volume={2},
  number={FSE},
  pages={242--265},
  year={2025},
  publisher={ACM}
}

@article{chambon2025bigo,
  title={BigO (Bench)--Can LLMs Generate Code with Controlled Time and Space Complexity?},
  author={Chambon, Pierre and Roziere, Baptiste and Sagot, Benoit and Synnaeve, Gabriel},
  journal={arXiv preprint arXiv:2503.15242},
  year={2025}
}

@article{godfrey1999benchmarking,
  title={Benchmarking quality management: how does it apply to the university alumni office?},
  author={Godfrey, Jayne M and Godfrey, Peter J},
  journal={Benchmarking: An International Journal},
  volume={6},
  number={1},
  pages={40--59},
  year={1999},
  publisher={MCB UP Ltd}
}

@article{erdweg2015evaluating,
  title={Evaluating and comparing language workbenches: Existing results and benchmarks for the future},
  author={Erdweg, Sebastian and Van Der Storm, Tijs and V{\"o}lter, Markus and Tratt, Laurence and Bosman, Remi and Cook, William R and Gerritsen, Albert and Hulshout, Angelo and Kelly, Steven and Loh, Alex and others},
  journal={Computer Languages, Systems \& Structures},
  volume={44},
  pages={24--47},
  year={2015},
  publisher={Elsevier}
}

@inproceedings{bai2024mt,
  title={Mt-bench-101: A fine-grained benchmark for evaluating large language models in multi-turn dialogues},
  author={Bai, Ge and Liu, Jie and Bu, Xingyuan and He, Yancheng and Liu, Jiaheng and Zhou, Zhanhui and Lin, Zhuoran and Su, Wenbo and Ge, Tiezheng and Zheng, Bo and others},
  booktitle={Annual Meeting of the Association for Computational Linguistics (ACL)},
  pages={7421--7454},
  year={2024}
}

@inproceedings{chiang2024chatbot,
  title={Chatbot arena: an open platform for evaluating LLMs by human preference},
  author={Chiang, Wei-Lin and Zheng, Lianmin and Sheng, Ying and Angelopoulos, Anastasios N and Li, Tianle and Li, Dacheng and Zhu, Banghua and Zhang, Hao and Jordan, Michael I and Gonzalez, Joseph E and others},
  booktitle={Int. Conf. on Machine Learning (ICML)},
  pages={8359--8388},
  year={2024}
}

@article{wang2024usersumbench,
  title={Usersumbench: A benchmark framework for evaluating user summarization approaches},
  author={Wang, Chao and Wu, Neo and Ning, Lin and Wu, Jiaxing and Liu, Luyang and Xie, Jun and O'Banion, Shawn and Green, Bradley},
  journal={arXiv preprint arXiv:2408.16966},
  year={2024}
}

@inproceedings{liu2025evaluation,
  title={Evaluation Under Imperfect Benchmarks and Ratings: A Case Study in Text Simplification},
  author={Liu, Joseph and Nam, Yoonsoo and Cui, Xinyue and Swayamdipta, Swabha},
  booktitle={NeurIPS Workshop on Evaluating the Evolving LLM Lifecycle: Benchmarks, Emergent Abilities, and Scaling},
    year={2025}
}

@inproceedings{mendoncca2024soda,
  title={Soda-eval: Open-domain dialogue evaluation in the age of LLMs},
  author={Mendon{\c{c}}a, John and Trancoso, Isabel and Lavie, Alon},
  booktitle={Findings of the Association for Computational Linguistics (EMNLP)},
  pages={11687--11708},
  year={2024}
}

@article{yim2024task,
  title={The Task-oriented Queries Benchmark (ToQB)},
  author={Yim, Keun Soo},
  journal={arXiv preprint arXiv:2406.02943},
  year={2024}
}

@inproceedings{agrawal2013further,
  title={Further Optimal Regret Bounds for Thompson Sampling},
  author={Agrawal, Shipra and Goyal, Navin},
  booktitle={AISTATS},
  pages={99--107},
  year={2013}
}

@article{schulman2017proximal,
  title={Proximal policy optimization algorithms},
  author={Schulman, John and Wolski, Filip and Dhariwal, Prafulla and Radford, Alec and Klimov, Oleg},
  journal={arXiv preprint arXiv:1707.06347},
  year={2017}
}

@misc{wu2023autogen,
  title         = {AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation},
  author        = {Wu, Qingyun and Bansal, Gagan and Zhang, Jieyu and Wu, Yiran and Li, Beibin and Zhu, Erkang and Jiang, Li and Zhang, Xiaoyun and Zhang, Shaokun and Liu, Jiale and Awadallah, Ahmed Hassan and White, Ryen W. and Burger, Doug and Wang, Chi},
  year          = {2023},
  eprint        = {2308.08155},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI}
}

@inproceedings{li2023camel,
  title     = {{CAMEL}: Communicative Agents for ``Mind'' Exploration of Large Language Model Society},
  author    = {Li, Guohao and Hammoud, Hasan Abed Al Kader and Itani, Hani and Khizbullin, Dmitrii and Ghanem, Bernard},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS)},
  volume    = {36},
  pages     = {51991--52008},
  year      = {2023}
}

@article{wang2024survey,
  title     = {A Survey on Large Language Model Based Autonomous Agents},
  author    = {Wang, Lei and Ma, Chen and Feng, Xueyang and Zhang, Zeyu and Yang, Hao and Zhang, Jingsen and Chen, Zhiyuan and Tang, Jiakai and Chen, Xu and Lin, Yankai and Zhao, Wayne Xin and Wei, Zhewei and Wen, Ji-Rong},
  journal   = {Frontiers of Computer Science},
  volume    = {18},
  number    = {6},
  pages     = {186345},
  year      = {2024},
  publisher = {Springer},
  doi       = {10.1007/s11704-024-40231-1}
}

@inproceedings{hong2024metagpt,
  title     = {{MetaGPT}: Meta Programming for a Multi-Agent Collaborative Framework},
  author    = {Hong, Sirui and Zhuge, Mingchen and Chen, Jiaqi and Zheng, Xiawu and Cheng, Yuheng and Zhang, Ceyao and Wang, Jinlin and Wang, Zili and Yau, Steven Ka Shing and Lin, Zijuan and Zhou, Liyang and Ran, Chenyu and Xiao, Lingfeng and Wu, Chenglin and Schmidhuber, J{\"u}rgen},
  booktitle = {Int. Conf. on Learning Representations (ICLR)},
  year      = {2024}
}

@article{gerkey2004formal,
  title     = {A Formal Analysis and Taxonomy of Task Allocation in Multi-Robot Systems},
  author    = {Gerkey, Brian P. and Matari{\'c}, Maja J.},
  journal   = {The Int. Journal of Robotics Research},
  volume    = {23},
  number    = {9},
  pages     = {939--954},
  year      = {2004},
  publisher = {SAGE Publications},
  doi       = {10.1177/0278364904045564}
}

@article{shehory1998methods,
  title     = {Methods for Task Allocation via Agent Coalition Formation},
  author    = {Shehory, Onn and Kraus, Sarit},
  journal   = {Artificial Intelligence},
  volume    = {101},
  number    = {1-2},
  pages     = {165--200},
  year      = {1998},
  publisher = {Elsevier}
}

@inproceedings{lappas2009finding,
  title     = {Finding a Team of Experts in Social Networks},
  author    = {Lappas, Theodoros and Liu, Kun and Terzi, Evimaria},
  booktitle = {ACM SIGKDD Int. Conf. on Knowledge Discovery and Data Mining (KDD)},
  pages     = {467--476},
  year      = {2009}
}

@article{mao2017survey,
  title     = {A Survey on Mobile Edge Computing: The Communication Perspective},
  author    = {Mao, Yuyi and You, Changsheng and Zhang, Jun and Huang, Kaibin and Letaief, Khaled B.},
  journal   = {IEEE Communications Surveys \& Tutorials},
  volume    = {19},
  number    = {4},
  pages     = {2322--2358},
  year      = {2017},
  publisher = {IEEE}
}

@article{ji2023survey,
  title     = {Survey of Hallucination in Natural Language Generation},
  author    = {Ji, Ziwei and Lee, Nayeon and Frieske, Rita and Yu, Tiezheng and Su, Dan and Xu, Yan and Ishii, Etsuko and Bang, Yejin and Chen, Delong and Dai, Wenliang and Chan, Ho Shu and Madotto, Andrea and Fung, Pascale},
  journal   = {ACM Computing Surveys},
  volume    = {55},
  number    = {12},
  articleno = {248},
  year      = {2023},
  publisher = {ACM},
  doi       = {10.1145/3571730}
}

@inproceedings{zheng2026rethinking,
  title     = {Rethinking the Reliability of Multi-Agent System: A Perspective from Byzantine Fault Tolerance},
  author    = {Zheng, Lifan and Chen, Jiawei and Yin, Qinghong and Zhang, Jingyuan and Zeng, Xinyi and Tian, Yu},
  booktitle = {AAAI Conf. on Artificial Intelligence},
  year      = {2026},
}

@misc{lee2026robust,
  title         = {Robust Multi-Agent LLMs under Byzantine Faults},
  author        = {Lee, Haejoon and Yun, Vincent-Daniel and Oh, Hyeonho and Panagou, Dimitra and Karimireddy, Sai Praneeth},
  year          = {2026},
  eprint        = {2605.09076},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI}
}

@misc{zhou2026agora,
  title         = {Agora: Enhancing LLM Agent Reasoning Via Auction-Based Task Allocation},
  author        = {Zhou, Kaiji and Leonardis, Ales and Feng, Yue},
  year          = {2026},
  eprint        = {2607.09600},
  archivePrefix = {arXiv},
  primaryClass  = {cs.MA}
}

@misc{patel2026sixsigma,
  title         = {The Six Sigma Agent: Achieving Enterprise-Grade Reliability in LLM Systems Through Consensus-Driven Decomposed Execution},
  author        = {Patel, Khush and Surendira, Siva and George, Jithin and Kapale, Shreyas},
  year          = {2026},
  eprint        = {2601.22290},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI}
}
```

---

## `gen_flows.py` (new)

New. Generates the two flow-chart figures and counts each panel's messages, to check them against the paper's formulas. Run `python3 gen_flows.py .` in the folder; with a second folder (`python3 gen_flows.py . slides`) it also writes each panel to its own file, for the slides (DEC-82).

### `gen_flows.py`, change 1 of 1

The whole file is new (lines 1–167). Its text is the final state below.

### Final state of `gen_flows.py`

```python
"""Generate the message-flow figures of the paper (fig_cft_flow.tex, fig_bft_flow.tex) as TikZ.

Run from this folder: python3 gen_flows.py .
With a second folder (python3 gen_flows.py . slides), it also writes each panel there as its
own file, flow_cft_a.tex ... flow_bft_b.tex, for the slides.

Each panel: one horizontal line per party, time left to right, one arrow per message.
A step is a message phase (arrows from its left edge to its right edge), a processing
phase (a box on each lane that computes), or an event (a crash or time limits).
The script also counts the messages per panel, to check them against the paper.
"""
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
GAP = 0.46          # vertical distance between lanes, cm
W = {"msg": 1.18, "proc": 0.92, "event": 0.95}


def panel(lanes, steps, letter, title, box_end=None):
    """lanes: names top to bottom. steps: (kind, label, data). Returns (tikz, message count)."""
    y = {i: -i * GAP for i in range(len(lanes))}
    x, xs = 0.0, []
    for kind, _, _ in steps:
        xs.append(x)
        x += W[kind]
    end = x
    crashed = {}                         # lane -> x where it crashed
    out, count = [], 0
    out.append(r"\begin{tikzpicture}[>={Stealth[length=1.6mm]},font=\scriptsize]")
    if box_end is not None:   # the same box for every panel of a figure, so that lanes line up
        out.append(rf"\useasboundingbox (-1.75,0.9) rectangle ({box_end:.3f},{-(len(lanes) - 1) * GAP - 0.62:.3f});")
    # step labels
    for (kind, label, _), x0 in zip(steps, xs):
        out.append(rf"\node[anchor=south,align=center,inner sep=1pt] at ({x0 + W[kind] / 2:.3f},0.18) {{{label}}};")
    # find crashes first, to draw lanes
    for (kind, label, data), x0 in zip(steps, xs):
        if kind == "event" and data.get("crash") is not None:
            crashed[data["crash"]] = x0 + W[kind] / 2
    for i, name in enumerate(lanes):
        out.append(rf"\node[anchor=east,inner sep=2pt] at (-0.08,{y[i]:.3f}) {{{name}}};")
        stop = crashed.get(i, end)
        out.append(rf"\draw[gray!55] (0,{y[i]:.3f}) -- ({stop:.3f},{y[i]:.3f});")
        if i in crashed:
            out.append(rf"\draw[gray!55,densely dotted] ({stop:.3f},{y[i]:.3f}) -- ({end:.3f},{y[i]:.3f});")
    for (kind, label, data), x0 in zip(steps, xs):
        x1 = x0 + W[kind]
        if kind == "msg":
            for src, dst in data["arrows"]:
                lost = dst in crashed and crashed[dst] <= x1
                style = "->,gray,densely dashed" if lost else "->"
                out.append(rf"\draw[{style}] ({x0 + 0.04:.3f},{y[src]:.3f}) -- ({x1 - 0.04:.3f},{y[dst]:.3f});")
                count += 1
        elif kind == "proc":
            for lane in data["lanes"]:
                out.append(rf"\node[draw=gray!70,fill=gray!18,rounded corners=1pt,minimum height=2.6mm,"
                           rf"minimum width={(W[kind] - 0.16) * 10:.1f}mm,inner sep=0pt,font=\tiny] "
                           rf"at ({x0 + W[kind] / 2:.3f},{y[lane]:.3f}) {{{data['text']}}};")
        elif kind == "event":
            xm = x0 + W[kind] / 2
            if data.get("crash") is not None:
                out.append(rf"\node[red!75!black,font=\normalsize\bfseries] at ({xm:.3f},{y[data['crash']]:.3f}) {{$\times$}};")
            for lane in data.get("timers", []):
                out.append(rf"\node[draw,circle,inner sep=0pt,minimum size=2.2mm,fill=white] (t{lane}x{int(xm*100)}) at ({xm:.3f},{y[lane]:.3f}) {{}};")
                out.append(rf"\draw ({xm:.3f},{y[lane]:.3f}) -- ++(0,0.08) ({xm:.3f},{y[lane]:.3f}) -- ++(0.06,0);")
    out.append(rf"\node[anchor=north west,inner sep=0pt,font=\footnotesize] at (-1.55,{y[len(lanes) - 1] - 0.22:.3f}) {{({letter}) {title}}};")
    out.append(r"\end{tikzpicture}")
    return "\n".join(out), count, end + 1.5


def all_to_all(members, skip_src=()):
    return [(s, d) for s in members if s not in skip_src for d in members if d != s]


# ---- propose, amend, rate: lanes 0 orch, 1 A (leader), 2 B, 3 C, 4 client
CFT = ["orchestrator", "A (leader)", "B", "C", "client"]
start = [("msg", "dispatch", {"arrows": [(0, 1), (0, 2), (0, 3)]}),
         ("proc", "run", {"lanes": [1], "text": "run"}),
         ("msg", "ballot", {"arrows": [(1, 2), (1, 3)]}),
         ("proc", "check", {"lanes": [2, 3], "text": "check"})]
finish_A = [("msg", "store", {"arrows": [(1, 2), (1, 3)]}),
            ("msg", "ack", {"arrows": [(2, 1), (3, 1)]}),
            ("msg", r"\shortstack{answer,\\decided}", {"arrows": [(1, 4), (1, 2), (1, 3)]})]
cft_a = start + [("msg", "approve", {"arrows": [(2, 1), (3, 1)]})] + finish_A
cft_b = start + [("msg", "reject", {"arrows": [(2, 1), (3, 1)]}),
                 ("msg", "versions", {"arrows": [(2, 1), (2, 3), (3, 1), (3, 2)]}),
                 ("msg", r"\shortstack{ranking\\request}", {"arrows": [(1, 2), (1, 3)]}),
                 ("proc", "rank", {"lanes": [1, 2, 3], "text": "rank"}),
                 ("msg", "rankings", {"arrows": [(2, 1), (3, 1)]})] + finish_A
cft_c = start + [("msg", "approve", {"arrows": [(2, 1), (3, 1)]}),
                 ("msg", "store", {"arrows": [(1, 2), (1, 3)]}),
                 ("msg", "ack", {"arrows": [(2, 1)]}),
                 ("msg", "answer", {"arrows": [(1, 4)]}),
                 ("event", r"\shortstack{A\\crashes}", {"crash": 1}),
                 ("event", r"\shortstack{time\\limits}", {"timers": [2, 3]}),
                 ("msg", r"\shortstack{takeover\\request}", {"arrows": [(3, 2)]}),
                 ("msg", r"\shortstack{store\\(view 1)}", {"arrows": [(2, 3)]}),
                 ("msg", "ack", {"arrows": [(3, 2)]}),
                 ("msg", r"\shortstack{answer,\\decided}", {"arrows": [(2, 4), (2, 3)]})]

# ---- rank, then agree: lanes 0 orch, 1..4 members (1 is the primary of view 0), 5 client
BFT = ["orchestrator", "1 (primary)", "2", "3", "4", "client"]
M = [1, 2, 3, 4]
bft_a = [("msg", "dispatch", {"arrows": [(0, m) for m in M]}),
         ("proc", "run", {"lanes": M, "text": "run"}),
         ("msg", "outputs", {"arrows": all_to_all(M)}),
         ("proc", "rank", {"lanes": M, "text": "rank"}),
         ("msg", "rankings", {"arrows": [(m, 1) for m in (2, 3, 4)]}),
         ("msg", r"\shortstack{pre-\\prepare}", {"arrows": [(1, m) for m in (2, 3, 4)]}),
         ("msg", "prepare", {"arrows": all_to_all(M, skip_src=(1,))}),
         ("msg", "commit", {"arrows": all_to_all(M)}),
         ("msg", "reply", {"arrows": [(m, 5) for m in M]})]
bft_b = [("msg", "dispatch", {"arrows": [(0, m) for m in M]}),
         ("proc", "run", {"lanes": M, "text": "run"}),
         ("msg", "outputs", {"arrows": all_to_all(M)}),
         ("event", r"\shortstack{1\\crashes}", {"crash": 1}),
         ("proc", "rank", {"lanes": [2, 3, 4], "text": "rank"}),
         ("msg", "rankings", {"arrows": [(m, 1) for m in (2, 3, 4)]}),
         ("event", r"\shortstack{view\\timers}", {"timers": [2, 3, 4]}),
         ("msg", r"\shortstack{view-\\change}", {"arrows": all_to_all(M, skip_src=(1,))}),
         ("msg", r"\shortstack{new-view\\(2 leads)}", {"arrows": [(2, m) for m in (1, 3, 4)]}),
         ("msg", "prepare", {"arrows": all_to_all(M, skip_src=(1, 2))}),
         ("msg", "commit", {"arrows": all_to_all(M, skip_src=(1,))}),
         ("msg", "reply", {"arrows": [(m, 5) for m in (2, 3, 4)]})]

counts = {}
def build(lanes, specs):
    ends = [panel(lanes, steps, letter, title)[2] - 1.5 for letter, title, steps in specs]
    parts = []
    for letter, title, steps in specs:
        tikz, n, width = panel(lanes, steps, letter, title, box_end=max(ends) + 0.1)
        counts[title] = n
        parts.append(tikz)
    return parts, max(ends) + 1.85

cft_parts, cft_w = build(CFT, [("a", "the vote passes", cft_a),
                               ("b", "both followers reject: the amendment round", cft_b),
                               ("c", "A crashes after releasing its answer; B takes over", cft_c)])
bft_parts, bft_w = build(BFT, [("a", "normal case", bft_a),
                               ("b", "the primary crashes; member 2 leads view 1", bft_b)])

def figure(parts, label, caption):
    body = "\n\\par\\medskip\n".join(r"\centering" + "\n" + p for p in parts)
    return (r"\begin{figure*}[t]" + "\n" + body + "\n" + rf"\caption{{{caption}}}" + "\n" + rf"\label{{{label}}}" + "\n" + r"\end{figure*}" + "\n")

(OUT / "fig_cft_flow.tex").write_text(
    "% Generated by gen_flows.py (run: python3 gen_flows.py .); edit the script, not this file.\n" +
    figure(cft_parts, "fig:cftflow",
           r"Message flow of propose, amend, rate with $f = 1$ (three members). Grey boxes are model calls; completion notices to the orchestrator are omitted. "
           r"(a) The leader's output is approved: 14 messages, as many as single-decree Paxos, but one run instead of three. "
           r"(b) Both followers reject; each sends its version to the other members, and every member ranks the versions: 22 messages. "
           r"(c) A stores its answer at B, releases it, and crashes before its decided notice. B and C's time limits end; B holds its own takeover request and C's, a majority, "
           r"finds the stored answer, stores it again in view 1, and releases the same answer."))
(OUT / "fig_bft_flow.tex").write_text(
    "% Generated by gen_flows.py (run: python3 gen_flows.py .); edit the script, not this file.\n" +
    figure(bft_parts, "fig:bftflow",
           r"Message flow of rank, then agree with $f = 1$ (four members). Grey boxes are model calls; completion notices are omitted. "
           r"(a) Normal case: outputs go to every member, rankings to the primary, and PBFT's pre-prepare, prepare, and commit decide a bundle of rankings: 47 messages. "
           r"(b) The primary crashes after sending its output. The others' view timers end, they exchange view-change messages, which carry their rankings, "
           r"and member 2, the next primary, proposes the bundle in its new-view message; dashed arrows go to the crashed member."))
if len(sys.argv) > 2:                    # one file per panel, for the slides
    for name, parts in (("cft", cft_parts), ("bft", bft_parts)):
        for letter, tikz in zip("abc", parts):
            (Path(sys.argv[2]) / f"flow_{name}_{letter}.tex").write_text(
                "% Generated by gen_flows.py (run: python3 gen_flows.py . slides); edit the script, not this file.\n"
                + tikz + "\n")
print({k: v for k, v in counts.items()}, f"widths cft {cft_w:.1f} cm, bft {bft_w:.1f} cm")
```

---

## `main.pdf` (new, binary)

New. The compiled paper, 19 pages. It is a binary file and is not shown.

---

## `sec_problem.tex` (deleted)

Deleted (DEC-87). The original stated feasibility constraints, weighted and Pareto objectives, and complexity by analogy. It was rewritten as the planning problem (DEC-75), shortened with its cost analysis moved to the model and its propositions removed (DEC-84), and finally folded into `sec_model.tex` as its last subsection. Its original text is below.

### `sec_problem.tex`, change 1 of 1

The whole file is deleted (original lines 1–44); `main.tex` no longer inputs it.

**Original**

```latex
\section{Problem Statement}
\label{sec:problem}

For a batch of tasks $T = \{t_1, \dots, t_k\}$ (or a rolling window of pending tasks, in the online setting) and candidate groups $\group$ (all feasible subsets of $A$ up to some max size), define a binary assignment variable:
$x_{t,G} \in \{0,1\} \qquad \text{— } 1 \text{ if task } t \text{ is assigned to group } G$.

\subsection{Feasibility constraints}
\label{sec:feasibility}

An assignment $x_{t,G} = 1$ is feasible only if all of the following hold:

\begin{enumerate}
  \item \textbf{Skill coverage}: $\Skill(t) \subseteq \Skill(G)$.
  \item \textbf{Trust adequacy}: $|G| \ge 2f+1$ (CFT) or $|G| \ge 3f+1$ (BFT) for the client's declared $f$, or, in the probabilistic formulation, $P(\text{correct output} \mid G) \ge p_{\min}(t)$.
  \item \textbf{Capacity}: $\sum_{t}\ \sum_{G \,:\, a_i \in G} x_{t,G} \le \Capacity(a_i)$ for every agent $a_i$, i.e., the number of currently active tasks/groups that $a_i$ is concurrently a member of may not exceed its concurrency capacity.
  \item \textbf{Deadline}: $\L(c_j,G,t) \le \Deadline(t)$.
  \item \textbf{Budget}: $\Cost(G,t) \le \Budget(t)$.
  \item \textbf{Assignment completeness/uniqueness}: $\sum_{G} x_{t,G} = 1$ for every task that must be served (or $\le 1$ with an explicit ``reject'' option if the system is allowed to drop tasks it can't profitably serve.
\end{enumerate}

\subsection{Objective / reward function}

Latency, throughput, and cost are in tension: lower latency usually means more redundant/nearby/expensive agents; higher throughput at fixed capacity means accepting more tasks, which raises average latency and cost. There are two standard, complementary ways to combine them — worth implementing \textbf{both}, since they answer different questions (one gives a single scheduling policy to run online, the other gives the tradeoff curve to \emph{choose} a policy from).

\paragraph{(a) Weighted scalarization (for a runtime-executable policy).}
\begin{align}
\max_{x} \quad & \sum_{t,G} x_{t,G} \cdot \Bigl[ w_L \cdot U_L\bigl(\Lat(c_j,G,t)\bigr) \;-\; w_C \cdot \Cost(G,t) \Bigr] \notag \\
& \qquad {}+\; w_\Theta \cdot \Throughput \label{eq:scalar}\\
\text{s.t.} \quad & \text{constraints in \S\ref{sec:feasibility}} \notag
\end{align}
where $U_L(\cdot)$ is a monotone-decreasing utility of latency (e.g., $1 - \Lat/\Deadline$, or a step function that is $1$ under deadline and $-\mathrm{penalty}$ over it — an SLA-violation penalty, the standard move in cloud scheduling), $\Throughput = \sum_t \sum_G x_{t,G}$ (tasks served per unit time), and $w_L, w_C, w_\Theta$ are tunable weights reflecting the operator's priorities. Problem~\eqref{eq:scalar} is a \textbf{weighted, multi-dimensional generalized assignment problem (GAP)} — GAP is NP-hard in general (it generalizes bin packing and multiple-knapsack), so exact solutions are only tractable at small-to-moderate scale; \S\ref{sec:hybrid}--\S\ref{sec:pseudocode} discuss what to do about that.

\paragraph{(b) Pareto/constrained formulation (for understanding the tradeoff space, and for capacity planning).}
\begin{align}
\min \quad & \Cost(G,t) \label{eq:pareto}\\
\text{s.t.} \quad & \Lat(c_j,G,t) \le \Deadline(t) \notag \\
& P(\text{correct} \mid G) \ge p_{\min}(t) \notag \\
& \text{[feasibility constraints from \S\ref{sec:feasibility}]} \notag
\end{align}
and separately study the achievable $(\mathrm{cost}, \mathrm{latency}, \mathrm{throughput})$ Pareto frontier by sweeping $\Deadline$ and system load. This framing is closer to what MEC-offloading and cloud-autoscaling papers actually report (e.g., ``at load $\rho$, minimum cost achieving P99 latency $\le X$ ms''), and it is the natural formulation for a research contribution framed as ``we characterize the Pareto frontier of $\{\mathrm{cost}, \mathrm{latency}, \mathrm{throughput}, \mathrm{fault\text{-}tolerance\text{-}level}\}$ and show our algorithm achieves a $(1\pm\varepsilon)$-approximation of it,'' which is a stronger and more publishable claim than ``we found some good weights.''

\subsection{Complexity classification}

Even \emph{ignoring} the trust/group-formation dimension entirely, matching tasks (each needing a specific skill subset, with a deadline, a budget, and a location-dependent latency) to a heterogeneous pool of agents (each with capacity limits and a fixed per-task cost) is already an instance of the \textbf{Generalized Assignment Problem} with side constraints — NP-hard, and hard to approximate better than a constant factor in general (GAP is APX-hard). Layering the \emph{group-formation} requirement on top makes each ``item'' in the assignment problem itself the output of a combinatorial sub-selection (choosing \emph{which} $2f{+}1$ or $3f{+}1$ agents, out of possibly many skill-qualified candidates, to bundle into group $G$ for a given task) — structurally this nests a \textbf{team-formation / minimum-cost-set-cover-like problem inside a GAP}, so the combined problem inherits (at least) GAP's hardness and plausibly is harder in the worst case for adversarially-structured skill/location distributions. Practically this means: don't chase an exact optimal solver except at small scale or for offline capacity planning; the right target is a good \textbf{approximation algorithm with a provable bound}, or a \textbf{fast heuristic validated empirically}, which is exactly the split proposed in \S\ref{sec:hybrid}.
```

### Final state of `sec_problem.tex`

The file no longer exists.

---

## `sec-hybrid-framework.tex` (deleted)

Deleted. The original's three-layer online hybrid: a periodically computed library of candidate groups, online matching, and learned reliability estimates. Replaced by the batch planner of `sec_planning.tex`; online operation and learned reliability are future work in `sec_conc.tex`. Its full text is below, so nothing is lost.

### `sec-hybrid-framework.tex`, change 1 of 1

The whole file is deleted (original lines 1–43); `main.tex` no longer inputs it.

**Original**

```latex
\section{Multi-Agent Framework}
\label{sec:hybrid}

Given the complexity result above and the fact that tasks arrive online (not as a known static batch), a \textbf{three-layer hybrid} is recommended rather than committing to one paradigm end-to-end. Each layer answers a different question, at a different time scale, and none of them alone is adequate: pure ILP is too slow for per-task online decisions; pure greedy heuristics have no way to reason about \emph{which} agents should even be considered as candidates for a given trust level; pure RL needs a reward signal and action space that are only well-defined once the first two layers exist.

\subsection{Layer 1 (slow time scale, offline/periodic): candidate-group synthesis via constraint optimization}
\label{sec:layer1}

Rather than solving the full task$\leftrightarrow$group assignment problem exactly, use combinatorial optimization to solve a \emph{cheaper, structural} sub-problem: \textbf{for each (skill-subset, trust-level, region) combination that actually occurs in the workload, precompute a small library of good candidate groups.} Concretely:

\begin{itemize}
  \item Cluster agents by $\Loc$ (so intra-group latency is bounded by construction — directly addressing the BFT co-location point from \S\ref{sec:consensus-overhead}) and by skill-subset coverage.
  \item Within each cluster, solve a small \textbf{set-cover / minimum-cost-quorum problem}: find the lowest-cost $2f{+}1$ (or $3f{+}1$) agents that jointly satisfy a target skill set and proficiency floor — this is a bounded-size instance (choosing among the agents in one geographic/skill cluster, not the whole pool), tractable via ILP/constraint programming (or, if clusters are still large, a greedy/LP-relaxation-with-rounding approximation with a provable ratio).
  \item Recompute this library periodically (e.g., every few minutes, or whenever agent churn/reliability estimates drift materially) — it is a \emph{design-time} artifact, not a per-task computation.
\end{itemize}

This layer's output is a manageable set of ``pre-vetted'' candidate groups per (skill, trust-level, region) — turning the online problem from ``search over all $\binom{n}{3f+1}$ subsets'' into ``pick among a few dozen precomputed groups,'' which is what makes Layer 2 fast enough to run per task.

\subsection{Layer 2 (fast time scale, online): admission control + weighted bipartite matching}

For each incoming task (or a small batched micro-window of tasks, e.g., every 50--100\,ms, standard practice in cloud schedulers to get some batching benefit without sacrificing responsiveness):

\begin{enumerate}
  \item Filter Layer-1's candidate groups to those satisfying the task's skill/trust/deadline/budget requirements and current residual capacity.
  \item Score each feasible $(\mathit{task}, \mathit{group})$ pair with the scalarized objective from \eqref{eq:scalar}.
  \item Solve the resulting (small, filtered) weighted bipartite matching — exactly via the Hungarian algorithm if the batch is small, or via a fast \textbf{online primal-dual / greedy-with-load-balancing heuristic} if sub-millisecond decisions per task are needed (this family of algorithms has known competitive-ratio guarantees for online bipartite matching and online GAP under adversarial or stochastic arrivals — e.g., water-filling-style greedy achieves a $(1 - 1/e)$-type guarantee under random-order arrivals, similar to the classical online-matching literature). This is also exactly the point where the system decides, per task, whether to \textbf{admit or reject/queue} it if no feasible group clears the deadline/budget bar — standard admission control, and the mechanism that keeps the system stable under overload rather than degrading every in-flight task's latency.
  \item Dispatch: the client's request goes to all members of the winning group; the appropriate agreement protocol (none / CFT / BFT) runs per \S\ref{sec:consensus-overhead}; the result (plus realized latency, cost, and correctness/agreement outcome) is logged for Layer 3.
\end{enumerate}

\paragraph{Queueing/throughput note.} Model each agent $a_i$ as an $M/G/\Capacity(a_i)$-style queue with service rate tied to its measured compute-time distribution; a group's effective throughput ceiling is bounded by its \emph{bottleneck member} (the slowest/lowest-capacity agent still required by the quorum), and average wait-in-queue adds an additional additive term to $\LatDispatch$ under load — via Little's Law, expected queueing delay grows sharply as any member's utilization $\rho_i \to 1$. This is what \S\ref{sec:feasibility}'s capacity constraint and Layer 2's admission control are jointly protecting against: without admission control, pushing $\Throughput$ in the objective would happily drive utilization toward 1 and blow up realized latency, so the two objectives (throughput, latency) need to be reconciled through this queueing relationship, not just through the scalarized weights alone.

\subsection{Layer 3 (continuous): online learning for reliability, cost, and latency estimates}
\label{sec:layer3}

$\Rel(a_i)$, and even the per-agent compute-cost and compute-time distributions used in the order-statistic latency estimates of \S\ref{sec:consensus-overhead}, are not known a priori with certainty — they should be \emph{estimated from observed outcomes} and refined over time. This is naturally a \textbf{bandit / Bayesian online-learning problem}: treat each agent (or each candidate group) as an arm, maintain a posterior over its reliability/latency/cost (e.g., Beta-Bernoulli for binary correctness outcomes, Gamma/Normal-inverse-Gamma for latency/cost), and use Thompson sampling or UCB-style exploration when Layer 2 has a near-tie between candidate groups — this both improves decisions over time and gives principled exploration when a new agent joins the pool with no track record yet. It is also the natural place to detect \textbf{drift or malicious behavior}: an agent whose empirical correctness rate degrades sharply, or whose behavior looks adversarial (e.g., its answers diverge from quorum consensus disproportionately often), should have its $\Rel(a_i)$ posterior downgraded accordingly, which both reduces its chance of being selected into a new candidate group (\S\ref{sec:layer1}) and, once $\Rel(a_i)$ falls below a floor, flags it for exclusion from the pool entirely. Under the homogeneous-agent assumption this is a purely quantitative demotion — there is no separate discrete fault class to reassign — but it still gives the system a feedback loop for dynamic trust reassessment that a static, assumed fault model can't provide on its own.

\subsection{Why this hybrid rather than a single paradigm}

\begin{itemize}
  \item \textbf{Pure exact optimization} (ILP over the whole pool, per task) doesn't scale to online, per-task latencies at any realistic agent-pool size — the search space is combinatorial in group formation on top of assignment.
  \item \textbf{Pure online greedy with no design-time structure} either has to brute-force group formation per task (slow) or hand-fixes groups statically (loses adaptivity to churn/location changes) — Layer 1 gives structure without sacrificing online speed.
  \item \textbf{Pure RL end-to-end} (state = full system state, action = task$\to$group assignment, learned via deep RL as in Decima-style learned cloud schedulers) is a legitimate alternative and worth citing as related work, but it typically needs a very large amount of training data/simulation to learn constraints (skill coverage, quorum sizing) that are \emph{known exactly} here — better to encode those as hard constraints (Layers 1--2) and reserve learning for the genuinely uncertain quantities (Layer 3), a much smaller and better-conditioned learning problem than learning the whole policy end-to-end. This is also more auditable — a system that decides trust-group composition and quorum sizes via hard-coded protocol math, with learning confined to reliability/cost estimation, is much easier to reason about and certify than one where ``does this group satisfy Byzantine fault tolerance'' is an emergent property of a learned policy.
\end{itemize}
```

### Final state of `sec-hybrid-framework.tex`

The file no longer exists.

---

## `sec-algorithm-sketch.tex` (deleted)

Deleted. The original's three algorithms for the hybrid (SynthesizeCandidateGroups, MatchTask, UpdateEstimates) and its complexity notes. Replaced by Algorithms 1 and 2 in `sec_planning.tex` and the complexity result in `sec_problem.tex`. Its full text is below.

### `sec-algorithm-sketch.tex`, change 1 of 1

The whole file is deleted (original lines 1–77); `main.tex` no longer inputs it.

**Original**

```latex
\section{Algorithm sketch}
\label{sec:pseudocode}

\begin{algorithm}[h!]
\caption{\textsc{SynthesizeCandidateGroups} — Layer 1, periodic/offline}
\footnotesize
\begin{algorithmic}[1]
\Function{SynthesizeCandidateGroups}{$A$, $\mathit{refresh\_interval}$}
  \State $\mathit{clusters} \gets \Call{ClusterAgentsByLocationAndSkillset}{A}$
  \State $\mathit{library} \gets \{\}$
  \ForAll{$\mathit{cluster} \in \mathit{clusters}$}
    \ForAll{$(\mathit{skillSubset}, \mathit{trustLevel}) \in \Call{ObservedWorkloadProfiles}{\mathit{cluster}}$}
      \State $f_{\mathit{target}} \gets \Call{InferFFromPolicy}{\mathit{trustLevel}}$
      \State $m_{\min} \gets \Call{QuorumSize}{\mathit{trustLevel}, f_{\mathit{target}}}$ \Comment{$1$, $2f{+}1$, or $3f{+}1$}
      \State $\mathit{candidates} \gets \{ a \in \mathit{cluster} : \mathit{skillSubset} \subseteq \Skill(a) \text{ and } q(a) \ge q_{\min} \}$
      \State $\mathit{group} \gets \Call{MinCostQuorum}{\mathit{candidates}, m_{\min}}$ \Comment{ILP / greedy set-cover}
      \State $\mathit{library}[(\mathit{cluster}, \mathit{skillSubset}, \mathit{trustLevel})]\mathrel{{+}{=}}[\mathit{group}]$
    \EndFor
  \EndFor
  \State \Return $\mathit{library}$
\EndFunction
\end{algorithmic}
\end{algorithm}

\begin{algorithm}[h!]
\caption{\textsc{MatchTask} — Layer 2, per-task or micro-batched, online}
\footnotesize
\begin{algorithmic}[1]
\Function{MatchTask}{$\mathit{task}$, $\mathit{library}$, $\mathit{currentLoad}$}
  \State $\mathit{trustLevel} \gets \Call{Translate}{\mathit{task}.\TrustReq}$ \Comment{or $p_{\min} \to f$ floor}
  \State $\mathit{feasible} \gets \emptyset$
  \State $\mathit{key} \gets (\Call{NearestCluster}{\mathit{task}.\mathit{client}}, \mathit{task}.\Skill, \mathit{trustLevel})$
  \ForAll{$\mathit{group} \in \mathit{library}[\mathit{key}]$}
    \If{$\Call{SatisfiesCapacity}{\mathit{group}, \mathit{task}, \mathit{currentLoad}}$ \textbf{and} $\Lat_{\mathrm{est}} \le \mathit{task}.\Deadline$ \textbf{and} $\Cost_{\mathrm{est}} \le \mathit{task}.\Budget$}
      \State $\mathit{score} \gets w_L \cdot U_L(\Lat_{\mathrm{est}}) - w_C \cdot \Cost_{\mathrm{est}}(\mathit{group}, \mathit{task})$
      \State $\mathit{feasible} \gets \mathit{feasible} \cup \{(\mathit{group}, \mathit{score})\}$
    \EndIf
  \EndFor
  \If{$\mathit{feasible} = \emptyset$}
    \State \Return \Call{RejectOrQueue}{$\mathit{task}$} \Comment{admission control}
  \EndIf
  \State $\mathit{bestGroup} \gets \arg\max_{(\mathit{group},\mathit{score}) \in \mathit{feasible}} \mathit{score}$ \Comment{or Hungarian over a batch}
  \State \Call{ReserveCapacity}{$\mathit{bestGroup}, \mathit{task}$}
  \State \Call{Dispatch}{$\mathit{task}, \mathit{bestGroup}$} \Comment{runs \S\ref{sec:consensus-overhead} protocol}
  \State \Return $\mathit{bestGroup}$
\EndFunction
\end{algorithmic}
\end{algorithm}

\begin{algorithm}[h!]
\caption{\textsc{UpdateEstimates} — Layer 3, continuous, after each completed task}
\footnotesize
\begin{algorithmic}[1]
\Function{UpdateEstimates}{$\mathit{task}$, $\mathit{group}$, $\mathit{outcome}$}
  \ForAll{$a \in \mathit{group}$}
    \State $\mathit{posteriorReliability}[a].\Call{Update}{\mathit{outcome}.\mathrm{correct}(a)}$ \Comment{Beta-Bernoulli}
    \State $\mathit{posteriorLatency}[a].\Call{Update}{\mathit{outcome}.\mathrm{computeTime}(a)}$ \Comment{Normal/Gamma}
    \State $\mathit{posteriorCost}[a].\Call{Update}{\mathit{outcome}.\mathrm{realizedCost}(a)}$
    \If{$\mathit{posteriorReliability}[a].\mathrm{mean} < \mathit{threshold}$}
      \State \Call{FlagForExclusion}{$a$} \Comment{removes $a$ from future candidate groups, \S\ref{sec:layer1}}
    \EndIf
  \EndFor
  \If{\Call{DriftDetected}{library entry used}}
    \State \Call{MarkStale}{library entry} \Comment{forces early Layer-1 refresh}
  \EndIf
\EndFunction
\end{algorithmic}
\end{algorithm}

\subsection{Complexity and approximation notes}

\begin{itemize}
  \item \textsc{MinCostQuorum} on a bounded cluster of size $\sim k$ choosing $m$ agents is a weighted set-multicover instance; the standard greedy set-cover algorithm gives an $H(m)$-approximation (harmonic number bound), or use ILP/CP-SAT directly since cluster sizes are meant to be small enough for exact solving at this (infrequent) time scale.
  \item \textsc{MatchTask}'s per-task filtering plus argmax is $O(|\mathrm{library\ entry}|)$, which is small by construction (Layer 1's whole purpose is to keep this list short) — this is what makes per-task latency acceptable for an online system.
  \item If several tasks are batched before matching (micro-batching), solving exact bipartite matching (Hungarian, $O(V^3)$ or better with sparsity) over a batch of size $\sim b$ against $\sim b$ candidate groups is cheap for realistic batch sizes (tens to low hundreds), and gives a real (not just greedy) optimum within the batch — a good middle ground between full-system ILP and pure per-task greedy.
  \item Online admission control under adversarial or stochastic arrivals has known competitive-ratio results (e.g., water-filling/greedy achieving $(1-1/e)$ of offline-optimal under random-order/secretary-style arrival models, or explicit competitive ratios for online generalized assignment / AdWords-style problems) — worth explicitly proving or empirically benchmarking a bound for the specific greedy variant used, since that is the kind of concrete theoretical claim that turns ``we built a scheduler'' into ``we built a scheduler with a provable worst-case guarantee,'' a meaningfully stronger research contribution.
\end{itemize}
```

### Final state of `sec-algorithm-sketch.tex`

The file no longer exists.
