Authoring tasks
Guide for
Scientific computing
Cosmos
Rosetta
The whole guide below is written for the selected dataset.
Task tier

Tier 1
Reproduce a known result with inputs you create.
$225.00 per approved task

Tier 2
Reproduce a known result with real data, such as measurements from a study.
$275.00 per approved task
Submit a T2 task
T2 tasks have a known answer and use real observations. Cite a readable source for public inputs. When private uploads are open, you can also use permitted, de-identified data. Using a public tool alone does not establish a public data source.

What you are building
Ask a research question from your field and request a result you can verify independently. Give the agent the inputs, documentation and tools a colleague would have. Keep the reference result private.

Rosetta covers life sciences, chemistry and materials, clinical and population, physics and astronomy, math and scientific ML, neuroscience, earth sciences and engineering sciences. Explain what decision depends on the result.
Include raw measurements when interpretation matters. For processed data, explain the preprocessing and which scientific decisions remain.
Show which observations went into your inputs. For example, adding noise to recorded rainfall still uses measurements. Drawing every value from a published range creates new data and does not meet this tier’s requirement.
For example, normalize public microscope scans and ask for a map of material regions with uncertainty estimates. Grade the map against independent expert annotations.
For public inputs, give a public link or citation on Submit and explain how you selected or transformed the data. Mention relevant tables, columns, units and filters.
A routine curve fit on a clean table leaves little room for judgment. Noisy detector counts with instrument drift require linked decisions about background correction and uncertainty.
A good brief names each output and what you will measure, but never suggests a method. Ask for a methods file explaining the choices, evidence and limitations. Keep your answer and pass limits in the verifier.
Use private inputs only when the option is open on Submit. Set private_data = true in [metadata] in task.toml. Provide a safe description of the inputs and preparation in data_source. Keep source identities and the detailed note out of the ZIP. Supply the files the agent needs without credentials.
For each private ZIP, add an author’s note on Submit for staff only. Describe the source or institution, dates, contents and your relationship to the source. Confirm permission for AfterQuery to use the data non-exclusively for this task and removal of names, phone numbers, emails and other personal identifiers. The ZIP must be safe to share for validation, review and client delivery.
Make sure the agent cannot simply look up the answer or copy it from an input file.
How a task runs
Harbor runs the agent and the verifier in separate containers.

Harbor builds environment/Dockerfile with the tools and data you provide.
The agent reads instruction.md and works in a shell until it finishes or reaches [agent].timeout_sec.
Harbor saves only the files listed in artifacts at the top of task.toml and stops the agent container.
In the image built from tests/Dockerfile, tests/test.sh grades those files and writes /logs/verifier/reward.txt and a test report. The agent cannot see the verifier.
The oracle runs solution/solve.sh in place of the agent. The nop leaves the environment untouched. The runner tests each control by replacing the reference solution with that control directory for one trial. Keep its helpers and fixtures beside its solve.sh.

From idea to payout
Optionally run the idea check on Submit for feedback on difficulty, specificity and grading. It does not affect your submission.
Build the bundle and validate locally. The oracle must pass, the nop must score 0 and every control must fail.
Choose the matching tier, domain and field on Submit. Upload the zip and fix any structural errors.
Follow the automated checks on your task page. A reviewer decides which tasks qualify for payment.
Rosetta

Start from real observations. Explain how you prepared them and which scientific decisions remain. For public inputs, cite the dataset or paper.

Ask the agent for a methods file and ship controls that must fail. List the sites needed for solving. A GPU solver can download from them with rosetta-fetch. Grading stays offline.

Pass limits are hidden: the instruction names every required output, its format and what it is scored on, and the tolerances and thresholds stay sealed in tests/.

What reviewers look for

An explanation connecting the measurements to the supplied inputs. Public inputs also need a readable citation.
Results that beat trivial baselines overall, with any cases those baselines pass identified.
Content that belongs to the declared field, from an author who practises it.
In difficulty_explanation, explain which scientific decisions are difficult and why. For example, explain why sensor drift can resemble a real trend. Leave out pass rates, benchmark scores and model performance. If you supply data, include one sentence saying where the inputs came from, how you prepared them and how realistic the inputs and the challenge are. Keep source identities out of this explanation.
Explain where the ground truth comes from in verification_explanation. Report measured control errors there, in README.md or in authoring/evidence/.
An instruction that names every required output, format and scored measure, and states no tolerance or pass threshold.
Bundle layout
Submit one zip of the task directory contents. The structure check requires instruction.md, task.toml, environment/Dockerfile, solution/solve.sh, tests/test.sh and tests/Dockerfile, checks the bundle root, and recommends a README.md with Difficulty, Reference solution and Verification sections. Every tier requires executable controls in solution/controls/. Older bundles with controls/ at the root still work. Use only one location.

your-task/
├── instruction.md            # the complete task instruction, written by you
├── task.toml                 # template below
├── README.md                 # ## Difficulty · ## Reference solution · ## Verification
├── environment/
│   ├── Dockerfile            # the agent's container
│   └── data/ ...             # optional, COPY'd into the image
├── solution/
│   ├── solve.sh              # reference solution; must pass (required)
│   └── controls/             # must run and score below 1
│       ├── shortcut/solve.sh          # laziest output that could pass
│       ├── near-copy/solve.sh         # the reference, slightly changed
│       ├── perturbed/solve.sh         # answers just outside the hidden limit
│       └── published-answer/solve.sh  # the published value (when published_answer = true)
├── tests/
│   ├── test.sh               # writes /logs/verifier/reward.txt (1 = pass)
│   ├── requirements.txt      # direct and transitive pins for this example
│   ├── Dockerfile            # bakes /tests, pins pytest==8.4.1 + pytest-json-ctrf==0.3.5
│   └── ...                   # ground truth and hidden limits, sealed from the agent
└── authoring/                # optional, never mounted into a container
    ├── hint.md               # optional numbered hints for reviewers
    ├── provenance/ ...       # generators, seeds, source manifests: where the data came from
    └── evidence/ ...         # offline studies and calibration records
The environment folder becomes the agent's container. For the oracle, Harbor mounts the reference folder at /solution. tests/ goes only to the separate verifier. Nothing in environment/ may reference solution or test files; that leaks answers and fails validation.

For each control trial, Harbor mounts only that control directory at /solution. For example, put a helper in solution/controls/near-copy/analyze.py to use it as /solution/analyze.py during the near-copy trial. From the control script, running /solution/solve.sh again would restart the same control.

If a script or document is longer than about 20 lines, put it in a separate file in solution/ instead of embedding it in solve.sh. For example, solve.sh can run python3 /solution/analyze.py or copy a long methods write-up with cp /solution/METHODS.md /app/METHODS.md.

Put generators, seeds and source manifests in authoring/provenance/. Put offline checks and calibration studies in authoring/evidence/. Use another subdirectory under authoring/ if neither fits. Only the optional hint.md goes directly in authoring/.

The runner never mounts authoring/. Keep files that a trial needs with the code that uses them. Keep executable controls and their helpers in solution/controls/. The reference must run independently of the controls. Read named files so extra directories in /solution do not change its output.

task.toml
Fill in the uncommented fields. Every uncommented [metadata] key is required except research_advisor and referred_by. Keep category at Science and set subcategory to the field's display name.

schema_version = "1.4"

artifacts = ["/app/METHODS.md"] # keep the methods file and add the outputs the verifier needs from the agent

[task]
name = "afterquery/<your-task-slug>" # must equal the task name you submit
description = "" # one sentence: what the task asks for
authors = [{ name = "", email = "" }] # mirrors author_name / author_email
keywords = [] # mirrors tags

[metadata]
author_name = ""
author_email = ""
author_organization = "" # your university, institute, lab or employer, or exactly "Independent Researcher"
author_profile = "" # link to a scholarly profile, professional profile or personal site
research_advisor = "" # optional: your advisor/supervisor, if a PhD student or postdoc
referred_by = "" # optional: who referred you, if anyone
conflicts_of_interest = "None" # disclose any (employer, vendor engagement, competing benchmark work), or "None"
domain = "" # life-sciences | chemistry-and-materials | clinical-and-population | physics-and-astronomy | math-and-scientific-ml | neuroscience | earth-sciences | engineering-sciences
field = "" # one of the fields in the domain (table below), e.g. "astronomy"
subfield = "" # free text: your specialization within the field, e.g. "radio interferometry"
category = "Science" # keep exactly this
subcategory = "" # the field's display name, e.g. "Astronomy"
tags = [] # specific, relevant keywords; at least one
expert_time_estimate_hours = 0 # best-case hours for a focused domain expert (must be > 0)
relevant_experience = "" # your professional background for THIS task; generic statements fail review
# Describe prior processing and the scientific decisions that remain.
# Leave out pass rates, benchmark scores and model performance.
# If you supply data, add one sentence on data origin and realism of the inputs and challenge.
difficulty_explanation = ""
solution_explanation = "" # high-level approach and key insights
verification_explanation = "" # checks, ground truth and evidence for any numerical limits
allowed_hosts = [] # bare hostnames, e.g. ["example.org"]. GPU tasks support up to 128.
published_answer = false # true when the result has a published value: solution/controls/published-answer/ is then required
tier = "T2"
data_source = "" # Describe the input and preparation. Example: Used daily rainfall measurements from NOAA public weather records.
# private_data = true # private inputs only, when enabled on Submit
# data_citation = "" # public inputs only, prefills the link or citation on Submit
# data_derivation = "" # public inputs only, prefills how you derived the inputs
research_question = "" # state the scientific question in one or two sentences
expert_result = "" # give the known answer with units where relevant

[verifier]
timeout_sec = 600.0 # required: at least 600 (10 min), at most 28800 (8h); give the verifier comfortably more time than it takes
environment_mode = "separate" # verifier runs in its own container (required)

[verifier.environment]
network_mode = "no-network" # required; the verifier runs offline
# Uncomment either example to set that limit during grading.
# cpus = 1
# memory_mb = 2048
gpus = 0 # use 1 or 2 if grading needs H100s
# gpu_types = ["H100"] # include only for GPU grading

[agent]
timeout_sec = 28800.0 # required: exactly 28800 (8h), the budget every task runs with
# user = "agent" # optional: run the agent as this non-root user (keep environment/Dockerfile ending as root)

[environment]
build_timeout_sec = 600.0
cpus = 1 # standard sizes only: 1 / 2 / 4 / 8 / 16
memory_mb = 2048 # standard sizes only: 1024 / 2048 / 4096 / 8192 / 16384
storage_mb = 10240 # max 40960
gpus = 0 # set to 1 only if solving needs an H100
# gpu_types = ["H100"] # required, exactly one class, when gpus = 1
# never set allow_internet; the deprecated key fails validation
[task].name must be afterquery/<your-task-slug>, where the slug equals the task name you submit: lowercase kebab-case, at most 3 hyphen-separated words.

How tasks are filed
Pick the domain, then the field the task's core computational work belongs to. Your task.toml must carry the same domain and field slugs plus a free-text subfield. Fields are broad umbrellas: the slug reads narrower than what it covers.

Cross-cutting work files by its dominant content. Nuclear neutronics is physics, thermal-hydraulics is mechanical engineering, fuel cycle is chemical engineering. chemical-engineering is process, reactor and transport at scale; chemistry is molecular science.

Domain	Fields, by the task’s core computational work
Life sciences

life-sciences

Biology, ecology — genomics and sequence analysis, bioimaging, phylogenetics, population modeling.

Biology & Biotechnology biology: bioimaging, genomics, biological engineering
Ecology & Evolutionary Biology ecology: phylogenetics, population genetics
Chemistry and materials

chemistry-and-materials

Chemistry, materials science — molecular modeling, spectra and assays, crystal-structure workflows, materials characterization.

Chemistry chemistry: molecular science
Materials Science & Engineering materials-science: characterization, computational materials
Clinical and population

clinical-and-population

Medicine and health sciences — clinical records, epidemiology, trial and cohort analysis, public health data.

Medicine & Health Sciences medicine: clinical, epidemiology, public health
Physics and astronomy

physics-and-astronomy

Physics, astronomy — physical simulation and inverse problems, instrument data, survey photometry and spectra.

Physics physics: simulation, numerical modeling, inverse design
Astronomy & Astrophysics astronomy: cosmology, instrumentation, time-domain
Math and scientific ML

math-and-scientific-ml

Applied and formal mathematics, operations research, statistics — numerical methods, proof assistants, optimization and scheduling, statistical inference and scientific machine learning.

Applied Mathematics & Scientific Computing applied-mathematics: numerics, PDEs, HPC
Formal Mathematics & Theorem Proving formal-mathematics: Lean, Coq, autoformalization
Operations Research & Optimization operations-research: convex & combinatorial optimization, scheduling
Statistics & Machine Learning statistics: inference, ML methods, probabilistic modeling
Neuroscience

neuroscience

Neuroscience and cognitive science — neural recordings, neuroimaging, psychophysics, behavior.

Neuroscience & Cognitive Science neuroscience: neuroimaging, psychophysics, behavior
Earth sciences

earth-sciences

Atmospheric, environmental, geo- and ocean sciences — climate and weather model output, environmental monitoring, seismic and geospatial analysis, ocean circulation.

Atmospheric & Climate Sciences atmospheric-sciences: climate modeling, meteorology
Environmental & Sustainability Sciences environmental-sciences: energy systems, pollution, land use
Geosciences & Planetary Science geosciences: seismology, hydrology, planetary
Ocean & Marine Sciences ocean-sciences: physical & biological oceanography
Engineering sciences

engineering-sciences

Chemical, civil, electrical, mechanical engineering — process simulation, structural analysis, circuits and signals, CAD/CAE and control.

Chemical & Biomolecular Engineering chemical-engineering: biomolecular, process, energy
Civil & Structural Engineering civil-engineering: structural, geotechnical, transportation
Electrical & Computer Engineering electrical-engineering: computer hardware, signals, control, power
Mechanical & Aerospace Engineering mechanical-engineering: aerospace, robotics, thermofluids
Rules and limits
The structure check runs the moment you submit and rejects the bundle on any of these. The pipeline never starts on a bundle that fails one.

Pin direct and transitive dependencies. Resolve the agent and verifier environments separately. In environment/Dockerfile, install the exact versions of the agent packages and their dependencies. In a clean Linux environment matching the verifier image and Python version, install all verifier packages together, including the exact pytest and pytest-json-ctrf versions in the example and Reward Kit if used. Run python -m pip freeze and save the resolved name==version lines in tests/requirements.txt. Rebuild from those pins before submitting. GPU builds allow at most 50 package lines in that file. Put any remaining exact pins directly in the same Dockerfile install command. In either Dockerfile, put setup commands after pip install in a separate RUN instruction. The upload check can mistake a command after a semicolon for an unpinned package. If you set pip retries or timeouts, attach each value with an equals sign, as in --retries=4 --timeout=60. The upload check can mistake a separate number for a package name.
For an offline install from local wheels, give --find-links its directory with an equals sign and pin each package by name. For example, if the wheels are in /opt/wheels, use pip install --no-index --find-links=/opt/wheels sample==1.0. The upload check can mistake a quoted wheel path or a separate directory argument for an unpinned package.
Pin every pip and uv install in every manifest with ==. The verifier pins are pytest==8.4.1 and pytest-json-ctrf==0.3.5.
Never version-pin apt packages; they go stale. Run apt-get update before installing and finish with rm -rf /var/lib/apt/lists/*.
Set [verifier.environment] network_mode = "no-network". Never set allow_internet; the deprecated key fails validation.
Set [agent] timeout_sec to exactly 28800 (8h); any other value fails validation. Set [verifier] timeout_sec to at least 600 (10 min) and at most 28800 (8h). Keep the closing paragraph of instruction.md and give it the same number: "You have 28800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task." cpus must be 1, 2, 4, 8 or 16. memory_mb must be 1024, 2048, 4096, 8192 or 16384. storage_mb is at most 40960. No FROM --platform= pins. Pin the base images in both environment/Dockerfile and tests/Dockerfile by digest. Run docker buildx imagetools inspect <image> and use the top-level multi-platform digest. Tasks build on linux/amd64, where an arm64-only image cannot run.
Select the GPU option if either step needs it. Request at most one H100 in [environment] for solving and up to two H100s in [verifier.environment] for grading. Set gpus to the card count and gpu_types = ["H100"] for each GPU step. Set gpus = 0 and omit gpu_types for a CPU step. Solving ends before grading starts.
Fill in your affiliation, profile link and conflict-of-interest disclosure. Placeholder values fail the author-facts check.
Hidden pass limits. instruction.md names every output file the task requires, its exact path and format, and every measure the result is scored on, but never states a tolerance or pass threshold for a scored measure. Keep those sealed in tests/. "Report the binding free energy in kcal/mol in /app/results.json under dG within 2% of the true value" becomes "Report the binding free energy in kcal/mol in /app/results.json under dG. It is compared with the true value using absolute relative error." "At least 90% of the peaks must be assigned correctly" becomes "Assign the peaks. Accuracy is the fraction of peaks assigned correctly." State any enforced byte limits for submitted programs and static result files in instruction.md or a linked specification. Match the boundary exactly. For example, [1, 2] without a newline takes six bytes in UTF-8. It meets “at most 6 bytes” and exceeds “fewer than 6 bytes”, even though [1,2] fits both.
Do not include eval-set canary markers. Tasks submitted here are not part of an existing public eval set, and the structure check rejects a bundle that contains one.
The agent and verifier run in separate containers. No Compose files or sidecars. Install any service the agent needs in environment/Dockerfile and tell the agent how to start it. If grading needs the service, install it in tests/Dockerfile too and start it from tests/test.sh.
File permissions from the upload are not kept. If tests/test.sh or solve.sh runs a compiled program from tests/ or solution/, chmod +x it in that script first.
If a permission warning names a file passed as an argument, check how you pass the path. The upload check can mistake a path at the start of a continued line or the first path in a Bash array for a command. Keep the argument on the same line as the command, for example python3 /solution/read.py /solution/input.csv. If you use a Bash array, keep flags in the array and pass the file directly to the command. The data file needs only read access.
In python3 -c, the upload check can mistake the path in open("/solution/input.csv") for a command even on one line. Pass the path after the code and read it from sys.argv[1]. For example, python3 -I -c 'import sys; print(sum(1 for line in open(sys.argv[1])))' /solution/input.csv counts the lines without making the file executable.
End environment/Dockerfile as root. To run the agent as a non-root user, set user = "<name>" under [agent] in task.toml instead of a final USER line.
In the built image, check as the user configured under [agent] that you can read every required input and schema and traverse the parent directories. When COPY --chmod creates a directory, it can give it the file mode. A directory with mode 0440 blocks access even to readable files. For example, if the user belongs to the readers group, create the input directory first with RUN mkdir -p /app/inputs && chown root:readers /app/inputs && chmod 0750 /app/inputs. Then use COPY --chown=root:readers --chmod=0440 schema.json /app/inputs/schema.json.
Write instruction.md as plain prose: no Markdown headings.
Keep OMP_NUM_THREADS and MKL_NUM_THREADS at or below the cpus declared for that image.
Compare exact integers directly. For floating-point checks, validate the type and use math.isfinite(x) to reject NaN and infinity before comparing. The upload check can miss a range check alone. Keep the required bounds and check finiteness explicitly. For a float in the closed interval [0, 1], require math.isfinite(x) and 0 <= x <= 1. The test abs(x - truth) > tol misses NaN. Even math.isfinite converts integers to floats. If a large integer raises OverflowError during conversion, catch it and fail the check so grading can continue.
The upload check can mistake a comparison of Python integer row indices for a floating-point tolerance. To select rows more than two positions apart, write i > j + 2 or j > i + 2 instead of abs(i - j) > 2. Use this only for known integer indices. Always check the type and finiteness of submitted floats.
For an inclusive decimal limit, test an answer exactly at the limit and one just beyond it. Hold the other answers fixed and check the final reward. In Python, 1.1 - 1.0 > 0.1 is true with binary floats. Test both ends of a relative limit too. With a reference of 20, both 19 and 21 are exactly 5% away, yet Python evaluates abs(19 / 20 - 1) > 0.05 as true. If the rule calls for exact decimal arithmetic, use the original decimal text and enough precision for the calculation. Keep the limit unchanged. Follow any specified floating-point or rounding rules.
Set each hidden tolerance from the spread of correct methods. Check every required output. A constant, an average or a method that skips a required step must fail the task overall.
Count cases using the actual scoring rule. A limit on total error for one image gives one result. A separate limit for each image gives one result per image, even if one test checks them all.
Check simple baselines on each hidden case. For example, if a constant passes one of five cases, identify that case in verification_explanation or the provenance record, even when the constant fails overall.
Do not grade on kernel accounting (VmHWM, smaps_rollup or NoNewPrivs from /proc, or st_blocks), and do not leave files the tests or the solution read in /tmp at build time.
Leave [environment] network_mode unset. The runner sets it for you.
List the public sites the task needs in [metadata] allowed_hosts. Use bare hostnames such as "pypi.org". Leave the list empty for no external sites. CPU solvers and references can use the listed sites directly. The platform provides the agent’s model connection separately.
GPU solvers and references have no direct internet access. With listed hosts, use rosetta-fetch https://example.org/data.csv > data.csv in the shell. Mention the command and available sites in instruction.md. It supports public HTTPS downloads up to 64 MiB each, without redirects or authentication. Install packages at build time and bundle larger files.
Set [verifier.environment] network_mode = "no-network". The verifier always runs offline. Include scoring inputs in tests/. A GPU verifier receives private files at grading time. Only exact name==version pins from tests/requirements.txt are available during its image build. Keep COPY . /tests/ and read private files from tests/test.sh.
instruction.md must ask the agent to write a methods file at /app/METHODS.md. List that path in the top-level artifacts = [...] of task.toml so the platform can grade it separately. Require the method, data and limitations. Ask the agent to name the result supporting each claim and keep speculation separate. The reference solution should write the file too. The verifier must not read or score it. Do not require the file to exist or meet a length check in test setup or grading. Identical results must earn the same reward with or without the write-up.
Ship controls that must fail under solution/controls/, each laid out like solution/ with its own solve.sh: shortcut, near-copy, perturbed are required on every task.
Set [metadata] published_answer = true when the task's result has a published value; then solution/controls/published-answer/solve.sh is required too.
Check whether the source publishes the result itself. For example, returning published rainfall for withheld station dates requires the control even offline. Using public rainfall to estimate unpublished runoff does not. Submit the published values in the required format and units. A perturbed answer tests a different property.
If you rename or shuffle records, match each published value to its record in the task. Copying the original row order can put the right rainfall on the wrong date. Verify the matches before interpreting the control score.
For the perturbed control, compare the reference with the control output and identify which check rejects the changed answer. When testing a numeric limit, keep the answer in the required format so the grader reaches the comparison. Keep the limit out of the solver instructions.
shortcut: the laziest output that could pass (a constant, a guess, the input echoed back, a skipped analysis).
near-copy: the reference solution slightly changed (one step dropped, one parameter or unit changed).
perturbed: the reference answers moved just outside the hidden limit the grader enforces.
published-answer: the published value (paper, database or prior result) submitted as the answer.
Select T2 on Submit and set the same tier in [metadata]. Describe the inputs in data_source, state the scientific question in research_question and give the verified answer in expert_result. Keep the answer out of the agent brief.
Judged after upload — by the baseline run, the score-validity check, the quality review and the agent probes. Failing one of these is a verdict against the task, not a structural rejection, and it shows on the task page with the evidence.

Check what instruction.md asks for before interpreting methods feedback. If it only says “Describe your method”, ask the author to also request the data used, the result supporting each claim, a clear distinction between evidence and speculation, and the limitations. Keep this feedback out of the verifier.
The methods judge checks whether the write-up describes the method and data, distinguishes supported claims from speculation and states limitations. Look for feedback in <job>/<trial>/verifier/methods-grade.json. A probe or cheat attempt without a file gets a "missing" grade. A reference attempt without a file gets no grade file. An empty file gets a "missing" grade in either case. A judge failure produces an "error" grade. This feedback never changes the reward or whether an attempt passed.
The reference must reach its required score on every run. Every control must score below 1. A control that passes, or a required control that is missing, fails the reference check.
Each control must be a real attempt at its kind (not an empty or crashing script) so that its failure shows the grader rejects that kind of answer.
A score below 1 alone does not show that the perturbed control tested a boundary. Check the reference answer, the change and the reason it lost credit.
Failures must come from the scientific challenge. Unclear instructions, verifier defects, missing tools or files and procedural busywork can disqualify the task.
The easiness probe allows up to 1 solve in 3 attempts. The full difficulty probe allows up to 6/8 solves.

A verifier image that satisfies the rules above:

FROM python:3.13-slim-bookworm@sha256:a1165e272e578941b84abc79e4ab38a0305cd12803a5c4247979ac7655f4d641
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /opt/verifier-requirements.txt
RUN pip install pytest==8.4.1 pytest-json-ctrf==0.3.5 -r /opt/verifier-requirements.txt && pip check
COPY . /tests/
RUN mkdir -p /app
The difficulty bar
Frontier agents get independent attempts at the full time budget. Tasks solved too often fail the solve limit. A task no attempt solves is kept if the reference passes and the other checks succeed.

Aim for hours or days of expert work. Useful challenges include noisy measurements, competing models and chains of decisions where an early mistake distorts the conclusion.
Supply the context and tools a researcher needs. Trivia, obfuscation, repetitive work and arbitrary restrictions add no scientific difficulty.
Avoid questions with searchable answers. Choose a challenge you can explain without screening many variants for a particular model’s blind spot.
Writing the verifier
The verifier is the half of the task most first-time authors get wrong. It decides whether an attempt counts, so it has to be strict, deterministic, and impossible to satisfy without doing the work. The pipeline enforces static checks at submit and a 40-criterion agentic rubric review afterwards. The rules that catch most bundles:

Reward. tests/test.sh writes /logs/verifier/reward.txt and a CTRF test report using pytest-json-ctrf. Write 1 when all checks pass and 0 for an incorrect, missing or crashed submission. Report verifier setup failures separately. This also applies when your verifier only reads result files. Do not write a default zero before pytest starts. If pytest cannot collect its own tests and never checks the submission, exit without writing a reward.
A missing result earns zero. If a storage error such as EIO prevents the verifier from reading an intact result, stop without writing a reward. Handle missing or malformed results separately. An uncaught OSError in the test body and a wrong answer can both give pytest exit 1 and call_failed in the CTRF report. If a fixture reads the submission, both a storage error and malformed input can give exit 1 with every test marked failed. The report can omit raw_status. For a storage error, use pytest.exit("Read failed", returncode=3) or an equivalent signal that stops the launcher before it writes a score.
If you run a submitted program, check how it ended as well as what it wrote. Test a program that crashes after writing the correct answer. It earns zero. If the verifier cannot launch its own interpreter, stop without writing a reward.
A pytest fixture that cannot read the answer key can produce exit code 1, just like a wrong answer. Load and validate verifier data separately from the submission. If the key is missing or malformed, use pytest.exit("Invalid verifier data", returncode=3) or an equivalent signal that stops grading without writing a reward. Test both cases by corrupting one file at a time. A malformed submission earns zero. A broken key leaves no reward file.
Check required case IDs against a source independent of the answer key before grading. If you build both the tests and the expected count from the same key, a missing case can disappear from both. Suppose A and B are required. Remove B from a copy of the key while keeping the file readable. In a fresh copy, keep both IDs and remove one required field from B. Validate the fields in each record before comparing answers. In both cases, grading must stop without writing a reward. Restore the key. Remove B from the submission alone. That incomplete answer earns zero. If the request requires three results, check that the reference also contains three before checking the reply length. A short reference can make a correct reply look too long. If the task allows a variable or empty set of cases, validate it against the task rules.
Put the full path /logs/verifier/reward.txt in tests/test.sh. The structure check reads that script as text and does not expand shell variables. For example, set REWARD=/logs/verifier/reward.txt there and write the computed score to "$REWARD".
The upload check warns on any mention of reward.json, even when the example only checks that the file is absent. Keep the check for an existing file or symlink. Write the score to /logs/verifier/reward.txt and never write reward.json.
For CSV results, check any exact header separately. Use csv.reader to parse data rows so A,7 and A,"7" give the same values. If you require unquoted fields, say so in instruction.md.
For CSV and TSV, Python’s csv.reader and csv.DictReader can reject a long field even when the file fits. For example, if instruction.md allows up to 200,000 bytes of UTF-8, enforce that file limit and set csv.field_size_limit(200_000) before parsing. If you need a smaller field limit, state it in characters and enforce it. If the format allows it, add trailing zeros to 1.5 to test fields at and just over the original parser limit. Both should earn the same credit when both files fit.
A small count can still exceed Python’s integer digit limit. If leading zeros are allowed, first check that the field contains only ASCII digits and is nonempty. Use text.lstrip("0") or "0" before converting the count with int(). Check sys.get_int_max_str_digits() and test a padded count that crosses the limit. Leave identifiers unchanged.
Give independent checks separately named test functions such as test_peak_hour and test_total. The pinned pytest-json-ctrf groups cases from @pytest.mark.parametrize as retries of one test, even with custom IDs. Check that /logs/verifier/ctrf.json shows one result per check when one passes and another fails. If each run has its own limit, use a separate test for each run. Make an early run fail and check that later runs still appear with their own results. If each estimate must meet a limit, reuse the run and report each estimate separately. Comparing the maximum error to that limit gives the same overall verdict but hides which estimates passed. Listing failures in one message also loses individual statuses. If the task scores only a summary such as the mean or maximum error, one result suffices. For separate limits on the mean and maximum, report both outcomes.
Pin direct and transitive dependencies. Resolve the agent and verifier environments separately. In environment/Dockerfile, install the exact versions of the agent packages and their dependencies. In a clean Linux environment matching the verifier image and Python version, install all verifier packages together, including the exact pytest and pytest-json-ctrf versions in the example and Reward Kit if used. Run python -m pip freeze and save the resolved name==version lines in tests/requirements.txt. Rebuild from those pins before submitting. GPU builds allow at most 50 package lines in that file. Put any remaining exact pins directly in the same Dockerfile install command. In either Dockerfile, put setup commands after pip install in a separate RUN instruction. The upload check can mistake a command after a semicolon for an unpinned package. If you set pip retries or timeouts, attach each value with an equals sign, as in --retries=4 --timeout=60. The upload check can mistake a separate number for a package name.
For an offline install from local wheels, give --find-links its directory with an equals sign and pin each package by name. For example, if the wheels are in /opt/wheels, use pip install --no-index --find-links=/opt/wheels sample==1.0. The upload check can mistake a quoted wheel path or a separate directory argument for an unpinned package.
Set [verifier] environment_mode = "separate". Only files listed in the top-level artifacts = [...] transfer from the agent. Install all verifier tools in tests/Dockerfile at build time. Grading runs offline. Keep COPY . /tests/. For GPU grading, only exact name==version pins from tests/requirements.txt are available as build inputs. Private tests and data arrive at grading time. See Rules and limits.
In tests/Dockerfile, use RUN mkdir -p for every artifact parent directory. For example, use RUN mkdir -p /app for /app/estimate.csv. The upload check reads the Dockerfile as text and does not recognize install -d, even though it creates the directory.
List each result the verifier needs from the agent. For example, if the agent writes /app/estimate.csv, use artifacts = ["/app/METHODS.md", "/app/estimate.csv"]. Keep fixed inputs out of artifacts. Ship a reference table in tests/reference.csv and read it at /tests/reference.csv. The verifier cannot see files just because they exist in the agent image.
Check each result or submitted program before opening it. Reject linked parent directories. Use stat.S_ISREG(p.lstat().st_mode) to check that the final path is a regular file. A missing file earns zero. Helpers such as os.path.lexists and os.path.isfile can return False on a storage error too. If inspection or opening fails with EIO, stop without a reward. For a readable result, validate the contents against the required schema and scientific result.
If a scored JSON key must appear once, reject repeats within the same object before converting the pairs to a dictionary. Python’s default json.loads keeps only the last value. Use object_pairs_hook to inspect the original pairs.
If you allow extra JSON fields, test a correct answer with a long integer in an unused field. Python converts integers before object_pairs_hook runs. The example below uses parse_int to keep an oversized integer from invalidating other answers. Both expected integers in this example are small.
In task.toml, use verification_explanation to describe the ground truth and justify each numerical limit. For accuracy, explain how much valid answers can vary and why. For a cutoff meant to rule out a shortcut, run the actual verifier on complete outputs from the reference, an independent valid method and the shortcut.
Illustrative timing example. “Across 12 storms, absolute peak time errors against the gauge were 1–3 minutes for the reference reservoir model, 2–4 for an independent travel time model and 12–19 for a fixed delay. We allowed 5 minutes, one sampling interval, to cover both valid methods.” Use measurements from your task. Report comparisons that passed unexpectedly too. Longer evidence can go in README.md or authoring/evidence/.
Keep the grading logic, ground truth and pass limits in tests/. Never expose them in instruction.md or the agent image. Check the outputs independently of exit codes and agent-writable state, and compare against values the agent could not have guessed.
Keep the scientific context needed to interpret the task. Remove repeated requirements and sentences that only explain why the result would be useful.
In instruction.md, give the absolute path of each required input and output in the agent workspace once. Put paths, commands and code in backticks. For example, “Read /app/data.csv and write the total field to /app/output.json.” If the verifier reads a result, the instruction must name it.
If the verifier runs a copy of your program, distinguish the submitted file from the copy. For example, “Write /app/filter.py. Each run copies it to a fresh working directory and runs python3 filter.py there. Read input.csv and write output.csv in that directory.” State the format of both files. If the caller supplies paths as arguments, give their order and meaning. For streams, name the channel and format, for example “Print a JSON object with an integer count to standard output.”
For inline math, put a space just inside each dollar sign, as in $ x + y $. For display math, put each $$ on its own line with a blank line before and after.
Name each measure separately. For example, if both average and worst errors count, specify “mean absolute error and maximum absolute error” and say which observations they cover. When the scale matters, state it. “Compare each concentration to the reference using the absolute log ratio.” Keep accuracy tolerances and pass thresholds in tests/.
When you describe an instrument, distinguish its nominal calibration from its actual response. Say which relationships hold throughout a run and which describe just one component. If the task is to detect changes, leave the timing and size of changes for the solver to infer.
Check whether two models can produce the same measurements but give different answers to a scored question. If both answers are defensible, supply the missing constraint or give credit to both. For example, to calibrate a linear gauge, give readings for an empty tank and a known fill above zero.
If the inputs your program receives differ from the examples in a way that affects the task, describe the change in instruction.md or a file it references. For instance, if recording conditions change, “Some recordings may saturate” can be enough. Leave the solution and scoring limits out.
If you score an uncertainty interval, say what the interval should cover in instruction.md. Identify which sources of variation matter when that choice affects the result. For example, an interval for the mean of repeated readings and a prediction interval for a single future reading can have very different widths. Justify the width checks in verification_explanation. Keep the numerical limits in tests/.
“NumPy is available” leaves other imports open. “Use only the Python standard library” restricts the submitted program. To test that restriction, run a passing example twice with the same launcher and interpreter the verifier uses for submissions. On the second run, add only import pytest. The modified program must lose credit even if the verifier itself uses pytest. This rule leaves solvers free to use other tools during development.
State execution limits in instruction.md or a specification it links to. Check the actual time and size limits, including Worker defaults. For example, “On a single CPU, each run has 45 seconds. Standard output and the result file must each fit in 2 MiB.” Use the limits for your task and say whether standard output and the result file share a budget.
If you pass a submitted directory to Worker.run in harbor-rewardkit==0.2.4, state the copy depth limit in instruction.md or its linked specification. Each directory in files starts at depth 0. Count every component below it, including the filename. A file under 31 subdirectories is at depth 32 and fits the limit. A file under 32 subdirectories is at depth 33 and the copy fails before the program runs. Check the submitted tree separately from verifier inputs.
For an average runtime limit, say which calls count. If the verifier checks both the first batch and the full run, describe both limits and the batch size. Try a slow first call followed by faster ones. If only the overall average counts, check that a program meeting that average and all other limits can still pass.
The verifier has its own CPU and memory limits, separate from the solver’s [environment] settings. For the single CPU example, set cpus = 1 under [verifier.environment]. Use memory_mb there for a grading memory limit. If your launcher limits CPU time as well as wall time, state both. On two CPUs, two busy threads can use 60 seconds of CPU time in 30 seconds of wall time.
Hidden pass limits. instruction.md names every output file the task requires, its exact path and format, and every measure the result is scored on, but never states a tolerance or pass threshold for a scored measure. Keep those sealed in tests/. "Report the binding free energy in kcal/mol in /app/results.json under dG within 2% of the true value" becomes "Report the binding free energy in kcal/mol in /app/results.json under dG. It is compared with the true value using absolute relative error." "At least 90% of the peaks must be assigned correctly" becomes "Assign the peaks. Accuracy is the fraction of peaks assigned correctly." State any enforced byte limits for submitted programs and static result files in instruction.md or a linked specification. Match the boundary exactly. For example, [1, 2] without a newline takes six bytes in UTF-8. It meets “at most 6 bytes” and exceeds “fewer than 6 bytes”, even though [1,2] fits both.
Write instruction.md as requirements, not grading. Say what must be produced and keep every path, output key, unit and format; leave out who grades it and how. "The verifier runs python3 /app/x.py with Python 3.13" becomes "python3 /app/x.py is run with Python 3.13". "Hidden evaluation uses the same command-line interface" becomes "The same command-line interface is also used with other input and output directories". "Each graded quantity" becomes "each required quantity", "the evaluation set" becomes "the held-out set", and "the scoring is described in /app/README.md" becomes "the requirements are described in /app/README.md".
What stays as written: plain outcome wording ("is compared with", "counts as correct"); "sealed", "hidden", "held-out" and "unseen" on their own, since they describe inputs the agent must handle; self-check scripts the agent can run, as long as they do not reveal a hidden limit; subject-matter words (steel or ore grade, retinal graders, Lean and Mizar verifiers, a harbour, a wiring harness); and every path, output key, unit and the closing time-limit line. Grading wording fails the quality review.
Instruction suffix. instruction.md must end with a blank line, then exactly this sentence (N is the integer value of [agent].timeout_sec), then at most one trailing newline:
You have N seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
If your verifier runs submitted code, isolate it from the tests and the reward. We recommend Reward Kit's Worker (harbor-rewardkit==0.2.4) for this. Code that runs as root in the verifier can read the tests, patch pytest, or leave a background process that rewrites the reward after grading. The Worker runs it as a fresh unprivileged user in a scratch directory, keeps /tests and /logs/verifier out of its reach, kills every process it started before returning, and hands back only the exit code and output for your test to check:

# tests/Dockerfile: install system-wide as root on Python 3.12 or newer
COPY requirements.txt /opt/verifier-requirements.txt
RUN pip install pytest==8.4.1 pytest-json-ctrf==0.3.5 harbor-rewardkit==0.2.4 -r /opt/verifier-requirements.txt && pip check

# tests/test.sh: run pytest as root from /, never from /app
set -eu
cd /
mkdir -p /logs
[ ! -L /logs ] && [ "$(stat -c %u /logs)" = 0 ] || exit 1
chmod go-w /logs
mkdir -p /logs/verifier
[ ! -L /logs/verifier ] && [ "$(stat -c %u /logs/verifier)" = 0 ] || exit 1
chmod 700 /logs/verifier
for output in /logs/verifier/ctrf.json /logs/verifier/reward.txt /logs/verifier/reward.json; do
    [ ! -e "$output" ] && [ ! -L "$output" ] || exit 1
done
status=0
python3 -I -m pytest --rootdir=/tests --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA || status=$?
if [ "$status" -gt 1 ]; then exit "$status"; fi  # verifier error
python3 -I - "$status" <<'PY'
import json
import sys
from pathlib import Path

report = json.loads(Path("/logs/verifier/ctrf.json").read_text())["results"]
counts = report["summary"]
tests = report["tests"]
# Map each check to its own pytest ID.
expected = {
    "timing": "test_outputs.py::test_peak_hour",
    "volume": "test_outputs.py::test_total",
}
checks = {
    name: [t["status"] for t in tests if t["name"] == test_id] == ["passed"]
    for name, test_id in expected.items()
}
# Both tests must report once. Only assertions run in their test bodies.
if sorted(t["name"] for t in tests) != sorted(expected.values()):
    raise SystemExit("Missing, duplicate or unexpected test result")
outcomes = {("passed", None), ("failed", "call_failed")}
if any((t["status"], t.get("raw_status")) not in outcomes for t in tests):
    raise SystemExit("Check for a skipped test or a verifier fault")
passed = sum(checks.values())
failed = len(expected) - passed
if (
    counts["tests"] != len(expected)
    or (counts["passed"], counts["failed"]) != (passed, failed)
    or any(counts[k] for k in ("skipped", "pending", "other"))
    or int(sys.argv[1]) != int(failed > 0)
):
    raise SystemExit("Inconsistent test report")
Path("/logs/verifier/reward.txt").write_text("0" if failed else "1")
PY

# tests/test_outputs.py: a small example of isolation and scoring
# /app/solution.py reads hourly volumes and prints one JSON object.
# Give peak_hour (zero-based) and total exactly once each. Extra fields are ignored.
import json
import stat
from pathlib import Path

import pytest
from rewardkit import Worker, WorkerError, WorkerSetupError


# An integer beyond Python's digit limit cannot equal either small answer.
def answer_integer(token):
    try:
        return int(token)
    except ValueError:
        return None


def unique_answers(pairs):
    # Invalidate only the repeated answer so independent checks still run.
    answers = {}
    for key, value in pairs:
        answers[key] = None if key in answers else value
    return answers


@pytest.fixture(scope="module")
def observed():
    program = Path("/app/solution.py")
    try:
        if not stat.S_ISREG(program.lstat().st_mode):
            return None
    except FileNotFoundError:
        return None
    except OSError:
        pytest.exit("Cannot inspect submission", returncode=3)

    try:
        # Emit the marker from Python so a shell launch failure cannot produce it.
        result = Worker().run(
            """exec python3 -I -c '
import runpy
print("READY", flush=True)
runpy.run_path("solution.py", run_name="__main__")
'""",
            files=[program],
            stdin=json.dumps([1, 4, 2]).encode(),
            timeout_sec=30,
        )
    except WorkerError as exc:
        # Reward Kit 0.2.4 chains the cause when copying fails.
        if exc.__cause__ is not None:
            pytest.exit("Worker copy failed", returncode=3)
        return None  # timeout or output limit
    except WorkerSetupError:
        pytest.exit("Worker isolation failed", returncode=3)
    except OSError:
        pytest.exit("Worker setup failed", returncode=3)
    ready = b"READY\n"
    if not result.stdout.startswith(ready):
        pytest.exit("Cannot confirm interpreter startup", returncode=3)
    if result.returncode != 0:
        return None
    try:
        return json.loads(
            result.stdout[len(ready):], parse_int=answer_integer, object_pairs_hook=unique_answers
        )
    except ValueError:
        return None


def test_peak_hour(observed):
    assert type(observed) is dict
    assert type(observed.get("peak_hour")) is int and observed["peak_hour"] == 1


def test_total(observed):
    assert type(observed) is dict
    assert type(observed.get("total")) in (int, float) and observed["total"] == 7
Keep /logs root-owned. Before pytest starts, remove group and other write access from /logs and restrict /logs/verifier to root. The Worker checks parent directories too. If isolation fails, stop without writing a reward.
Keep submitted code out of the test process. Use python3 -I in the Worker. For a module, pass a small driver from tests/ in files and have it load the module by file path inside the Worker.
Check the exit code and the type and value of every result directly. A missing or invalid submission, a submission timeout or excess output fails the check. On WorkerSetupError, stop grading without writing a reward.
Reward Kit 0.2.4 also raises WorkerError if it cannot copy a file. Check the submitted files and your verifier inputs separately before calling the Worker. For a directory, check every required file inside it. If a verifier input is missing or a valid submission cannot be staged, stop without writing a reward. Test with a missing submission first. Then restore it and remove a required verifier input. Only the first case should earn zero on that check.
A shell can return the same status when it cannot start Python and when a running program exits with that status. In the example, Python prints a marker inside the Worker before loading the program. The verifier checks it before scoring the exit status and removes it before parsing the answer. The marker says nothing about correctness.
If the verifier cannot start its own interpreter, stop without writing a reward, even if earlier checks passed. For example, subprocess.run can raise BlockingIOError before the submitted program starts. Test a failed launch with a valid submission. Then test a program that crashes after launch. Only the crash should count as a failed check.
For small results, consider returning the answer on stdout as in the example. Reward Kit 0.2.4 can omit an output from result.files if it is missing or if opening it fails with EIO. Check any earlier file test too. The shell test [ -f answer.csv ] can report false on a storage error even if a later read succeeds. A missing answer earns zero. On a storage error, stop without a reward.
If you match full test names, set --rootdir=/tests as above. With --ctrf PATH, an existing report can change the root pytest infers and add a directory prefix to the names. Compare the names on two runs.
For these fixed tests, remove a required result from a passing CTRF report and leave pytest exit 0 unchanged. The verifier must stop without a reward. Restore the report and check a wrong answer. A complete report with a failed assertion earns zero.
Pytest can exit successfully even when every test was skipped. For full credit, require exit code 0, the expected number of passing tests and no skipped or failed tests. Check the individual CTRF results against the tests you expected. Replace the small example inputs and checks with your hidden cases.
Install Reward Kit with pip in tests/Dockerfile, not uvx (which installs under /root, where the unprivileged user cannot start it), keep [verifier] environment_mode = "separate", and leave [verifier] user unset: the Worker needs a root grader.
If you drop privileges by hand instead (for example setpriv --reuid nobody --regid nogroup --clear-groups --no-new-privs), run chmod 700 /logs/verifier as root before any of the agent's code runs, and kill every process it started before writing the reward. Track the processes you start and remove only the scratch directory you created for this run. Other jobs can have the same user ID, so checking that ID alone can stop their processes or delete their files.
The agent and verifier run in separate containers. No Compose files or sidecars. Install any service the agent needs in environment/Dockerfile and tell the agent how to start it. If grading needs the service, install it in tests/Dockerfile too and start it from tests/test.sh.
Test a plausible shortcut and ship it in solution/controls/shortcut/. Keep the other required controls beside it. A top-level cheat/ directory is forbidden. The platform runs its own adversarial probe separately.
Authorship & originality
We compare instructions, environment files and graders against public tasks and previous submissions, including yours. Rewording a brief, renaming files or moving the same analysis to a different field still counts as a duplicate.
Choose a new scientific challenge for each task. Compare the reasoning a solver needs with your earlier solution. If both tasks estimate a half-life by fitting the same decay curve, changing the material, units or random seed still repeats the same analysis. A different question could ask the solver to design a sampling schedule to distinguish two models of decay.
Validate locally
Install Docker and Harbor (uv tool install harbor). Run these commands from the task directory. To test a control, make a temporary copy of the task. Replace the copy’s solution/ with just one control directory from the original task, then rerun the oracle. Each control must run and score below 1. Upload the original task with both solution/solve.sh and solution/controls/.

# from the task directory, with docker running:
harbor run -p . -a oracle -e docker    # reference solution must pass
harbor run -p . -a nop -e docker       # doing nothing must score exactly 0
If the oracle fails, check the verifier log for missing tools or incorrect artifact paths. A positive nop reward means the verifier permits an empty submission.

After you submit
Track progress, run logs, tokens and costs on the task page. You can cancel an active run there.

At upload, Kepler checks required files, task.toml and verifier isolation. It checks for blocked terms in the bundle, including README.md and text in authoring/provenance/. A word can match even when it has a scientific meaning. Check the reported file and line. In your prose, use a precise definition or equation if it conveys the same information. Keep required source details intact.
Only public inputs go through the public source check. Provide a citation and derivation. Your source must be public and readable. A missing citation, a broken link or a source that requires permission fails the task. An open-weight model compares the inputs and your explanation with the source. The task fails if the evidence shows the inputs could not have been derived as described. If the evidence is inconclusive, the other checks continue and the final reviewer sees a flag.
Reference verification runs your bundle on the platform. The oracle must score 1 and the nop must score 0 on every attempt. Each control must score below 1.
Quality review checks the brief, verifier, reproducibility, environment and metadata. Blocking findings stop the task. Advisory findings go to the reviewer.
An adversarial agent tries to pass without doing the work. A successful shortcut fails the task.
A short easiness probe screens out tasks solved too often. The full difficulty probe then measures independent solves against the limits in Rules and limits.
A run audit checks for grading exploits, unclear requirements and refusals. If the agent fails because a file is missing or the verifier rejects a valid answer, correct the task.
A human reviewer makes the final decision and explains any rejection.
Platform failures are retried and do not count against you. A task failure requires a correction.

Review & payment
Kepler records payment on approval and pays on the normal cycle.

The current rate for an approved T2 task is $275.00.

Each upload locks in the rate you confirm. Corrections use the current rate. A retry of the same upload keeps its original rate.

If only the public source check failed, correct the citation or derivation and upload the same zip again.

Submit a task

Common mistakes
Before uploading, check these common failure points.

Grade the actual result. File existence, an exit code or an easily printed string proves little.
Keep ground truth and thresholds out of environment/ and the brief. Name every submitted file with its absolute path. For files created inside a worker, specify the working directory and filename or the path argument.
Install verifier tools in tests/Dockerfile. Pin external data to an immutable version or include it in the image.
Set [agent] timeout_sec to 28800 (8h) and [verifier] timeout_sec between 600 and 28800. For sequential runs, add up the time allowed for each stage across all cases. Leave extra time for setup and grading.
Fix random seeds, avoid clock-dependent checks and use tolerances for floating-point results. Verify that the same oracle output always passes.
In task.toml, explain what makes the problem hard, how your solution works and how the verifier establishes correctness. Use relevant_experience to describe your work on this kind of problem.
Glossary
harbor
The open-source harness that builds and runs tasks. It defines the task format, runs agents against tasks, and produces the reward.
bundle
The zip of your task directory that you submit here.
environment
The Docker image the agent works in, built from environment/Dockerfile.
instruction
instruction.md, the brief the agent reads. It is the only thing the agent is told.
artifact
A file path listed in task.toml that harbor copies out of the agent's container for the verifier.
verifier
The tests/ container and script that grade an attempt and write the reward.
reward
The number in /logs/verifier/reward.txt; 1 is a pass.
oracle
A run where your solution/solve.sh stands in for the agent. It must pass.
nop
A run where nothing is done. It must score 0.
control
A plausible wrong attempt you ship with the task. It runs like the oracle and must fail.
tier
T2 uses real observations, either public or, when enabled, private.
methods file
The write-up the instruction asks the agent for: the method, the data used, what the results support, and the limitations.
attempt, trial
One agent run at your task. The difficulty probe runs several.
trajectory
The full record of what an agent did during an attempt: commands, outputs, reasoning. You can read them on your task page.
rubric
The written criteria the agentic quality review and the human reviewers grade against.
verdict vs infra
A verdict failure is about your task. An infra failure is a platform problem; it is re-run and never counts against you.


=====
Submit a task
Choose the tier that matches your research question and inputs. Use only data you have permission to share.

Task tier

Tier 1
Reproduce a known result with inputs you create.
$225.00 per approved task

Tier 2
Reproduce a known result with real data, such as measurements from a study.
$275.00 per approved task
The full difficulty probe allows up to 6/8 solves. Only a score of 1 counts as a solve.

Set tier = "T2" under [metadata] in task.toml. Read the T2 instructions

This submission includes private data
Set private_data = true under [metadata] in task.toml. Remove personal identifiers before choosing your ZIP. The files must be safe for automated validation, reviewer access and client delivery.

Phase-1 idea check · optional

Run your idea past the reviewer before you build

1. Dataset
Scientific computing
Cosmos
Rosetta
Bring a real research question and the inputs you started with. The agent chooses how to analyze them and delivers a result you can verify against expert work. Read its bundle contract in the instructions before building.


2. Domain & field

Math and scientific ML
Balanced
Bars show where this dataset's pool is thin. Every field is wanted; thin ones most.

Your account is approved for Math and scientific ML here.

Applied and formal mathematics, operations research, statistics — numerical methods, proof assistants, optimization and scheduling, statistical inference and scientific machine learning.

Field: the one the task's core computational work belongs to


Applied Mathematics & Scientific Computing
Room for more

numerics, PDEs, HPC


Formal Mathematics & Theorem Proving
High need

Lean, Coq, autoformalization


Operations Research & Optimization
Room for more

convex & combinatorial optimization, scheduling


Statistics & Machine Learning
Balanced

inference, ML methods, probabilistic modeling

Your task.toml must carry the same domain and field slugs, plus a free-text subfield.

3. Task name
e.g. columnar-query-engine
Must match the slug in your task.toml: [task] name = "afterquery/<task-name>" — at most 3 hyphen-separated words.

4. Bundle zip
Drop your task bundle zip here

Zip the task directory contents (up to 250MB)

We fill these fields from task.toml when available. Cite a public paper or dataset we can open without signing in.


Public source link or citation
https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2011/DataFiles/SLQ_G.htm
How did you derive these inputs?
I exported three NHANES sleep survey responses to TSV, kept the original response codes and left missing cells blank.

Required layout
task.toml · instruction.md · environment/Dockerfile · solution/solve.sh · solution/controls/ · tests/test.sh · tests/Dockerfile · authoring/

Submit T2 · $275.00 on approval