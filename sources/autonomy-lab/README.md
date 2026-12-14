# Autonomy Lab v0.2 — expanded research application

**The original project goal is unchanged:** a from-scratch, locally deployed personal AI with the capabilities of Dots, operating its own private VM on the existing RTX 3060 laptop. This release is executable research infrastructure with an actual bundled corpus. It is **not a trained or proven Dots-equivalent agent**. Neither this corpus nor the successful software tests establish general intelligence.

## New in v0.2

- **1,403 distinct verified episodes**, 4,513 action examples, 42 task families. Of these, 871 are basic restricted workspace episodes, 502 are broader terminal episodes, and 30 are graphical fixture episodes. The terminal corpus was executed in temporary Linux workspaces using original deterministic reference solutions; the graphical corpus was collected from actual Tk applications on an isolated Xvfb display using XTest mouse/keyboard input, with 144 captured screenshots. Every retained trajectory passed its supplied outcome checks. Neither corpus is a collection of real VirtualBox/OSWorld desktop sessions. There are only 30 GUI episodes; visual diversity and long-horizon competence remain significant limitations.
- The Model training page loads both bundled compressed JSONL corpora directly and can ingest local `.jsonl`, `.jsonl.gz`, `.txt` or `.txt.gz` files. It can export independently verified, non-held-out live demonstration and training episodes with images and source metadata. No public third-party dataset is bundled. The complete source manifest is in `corpus/`.
- The Task studio offers named task families (32 terminal, five graphical, and two separate held-out terminal families), selects a real VM for broad/GUI tasks, and continues to support arbitrary instructions. The five original file task families are retained. Graphical fixtures require `python3-tk` and a guest display of at least 800×600. They launch actual applications; the model can operate them via mouse/keyboard. The supplied task checkers are not adversarially hardened and do not prevent every form of reward gaming.
- A reversible byte BPE tokenizer is trained locally from original corpus text. The included tokenizer has 961 tokens. New student checkpoints can use that tokenizer or the legacy byte tokenizer; old byte checkpoints are still loadable. Checkpoints embed their tokenizer merges. An optional script trains a new vocabulary on user-selected language corpora before model initialization. Do not change a trained model's tokenizer in place.
- Training reports actual token counts and skipped overlong responses, offers optional activation checkpointing and optimizer-state continuation. It does not silently truncate an action into malformed JSON. The trainer is still a single-GPU, sequential-example implementation, not a distributed or compute-optimized pretraining engine. No full-scale pretrained model is included.

### Start a training run with the included corpus

1. Extract the ZIP and launch `start.cmd` on the RTX 5080 desktop. For a quick software test, initialize a smoke checkpoint with the BPE tokenizer. For research use, initialize a larger preset (after measuring memory and training throughput). Every student starts from random weights.
2. In Model training, select the initialized checkpoint and a unique output name. The default terminal and GUI sample limits encompass the included corpus. To use only the bundled corpus, set the generated task count to zero. Lower sample limits for smoke testing. Start supervised training; observe measured loss and token throughput. The first pass does not establish intelligence.
3. In Task studio, select a named family or provide your own objective and checks. Run the trained student on real VMs (after provisioning). Select a frozen evaluation mode for tests. The reference policy is deterministic software, not the student. A pass by the reference is not evidence of learned skill.
4. Collect more verified demonstrations, export them, and train successive checkpoints. Only after basic skills emerge should you use online policy-gradient training and adaptive curriculum. Keep reserved tests separate.

### Expand the corpus on your own hardware

The bundled data is intentionally versioned and measurable, not a substitute for the billions of tokens and diverse experiences potentially required by the original goal. The builders can generate more original terminal and screen-conditioned examples. In Linux/WSL with the necessary dependencies, run:

```sh
python scripts/build_corpus.py --per-family 128 --basic 2000 --output expanded-corpus
# Actual GUI screen collection: requires Xvfb, python3-tk, libXtst and Pillow.
python scripts/build_gui_corpus.py --per-family 128 --output expanded-corpus
```

Use those generated paths as local corpus imports; the corpus builders do not execute model-generated or externally sourced commands on the host. For Windows-native VirtualBox, launch the lab and configure isolated guests, then use the live collector:

```powershell
.\.venv\Scripts\python.exe scripts\collect_vm_corpus.py --per-family 10 --parallel 2 --policy reference --export vm-collection
```

All real VM agents are observable in the dashboard. An optional teacher may generate new demonstrations; they must pass independent verification to be exported. The collector is a new Windows/VirtualBox path not tested on physical hardware here. Alternatively, launch tasks in the UI and use the Export control. Screenshots and trajectories are copied into a portable corpus directory.

For general language pretraining, install the optional `datasets` dependency and stream user-approved public training data. Review source terms, privacy, quality and licensing first. For example, [FineWeb-Edu](https://huggingface.co/datasets/HuggingFaceFW/fineweb-edu) provides a large general-language dataset; [SmolTalk](https://huggingface.co/datasets/HuggingFaceTB/smoltalk) provides instruction data. These are not independently verified computer-use episodes. The optional fetcher was not exercised against the network in this build; the environment could not install additional packages.

```powershell
.\.venv\Scripts\python.exe -m pip install datasets
.\.venv\Scripts\python.exe scripts\fetch_corpus.py --dataset HuggingFaceFW/fineweb-edu --config sample-10BT --mode text --records 10000 --max-chars 20000000 --output data/language.jsonl.gz --accept-source-terms
.\.venv\Scripts\python.exe scripts\train_tokenizer.py --input data/language.jsonl.gz --vocab 2048 --output corpus/tokenizer.json
```

The external fetcher records provenance, deduplicates rows and only accepts the training split. A generic JSONL importer accepts `{"prompt":"...","response":"...","image":"relative/path.png","split":"train"}` records. Actual public GUI datasets such as [ScaleCUA-Data](https://huggingface.co/datasets/OpenGVLab/ScaleCUA-Data) require a dataset-specific action/coordinate adapter and license review before training; an automatic ScaleCUA converter is **not included**. Do not import arbitrary incompatible actions as if they were the lab's action schema. Large corpora should be trained in shards; the GUI has an import row limit and JSONL row offset. `scripts/train_tokenizer.py` can also be pointed at local approved corpus files. Training from scratch on billions of tokens will require significant measured GPU time and more optimized batching and dataset streaming than this version provides.

### Validation in this build

10 automated tests pass (including the original six). Corpus manifests, hashes, all action rows, the screen files, held-out exclusion, tokenizer round trip, old and new checkpoint loading, actual gradient updates using both packaged corpora, local JSONL validation, and verified episode export were exercised. Node syntax validation passed. The corpus builder and graphical reference collector were executed in Linux. The app still requires Windows, CUDA, Guest Additions, VirtualBox and real-world model capability tests on your computers. No learned pass-rate, commercial-agent parity, or hardware fit has been established.

---

## Original application setup and operational reference

A Windows-oriented research application for training a neural computer-use policy from random weights and deploying it as a persistent local personal agent. **Experimental release; not a proven local Dots replacement.** The full objective is unrestricted, reliable autonomous computer operation with persistent memory and proactive behavior, running on the RTX 3060 laptop. This implementation provides an executable foundation for that objective, not evidence that it has been achieved.

## Start the app on Windows

1. Install Python 3.12 (including the `py` launcher), a compatible NVIDIA driver, and [VirtualBox](https://www.virtualbox.org/wiki/Downloads). Use the 5080 desktop for training. VirtualBox is required for actual desktop work, but not for the restricted smoke-test workspace.
2. Extract this ZIP to a local directory with substantial free space. Double-click **start.cmd** (or open PowerShell and run `powershell -ExecutionPolicy Bypass -File .\start-windows.ps1`). The launcher creates an isolated Python environment and installs dependencies including a CUDA 12.8 PyTorch wheel. Internet is needed for installation. If the pinned wheel index is unavailable or incompatible, install the supported CUDA-enabled PyTorch build from [pytorch.org](https://pytorch.org/get-started/locally/) and run `python run.py` within the virtual environment.
3. The app opens at **http://127.0.0.1:8765**. Check the CPU/CUDA indicator. The server binds localhost only. Do not expose the API to other computers or the internet; it has no authentication.
4. First launch is empty by design: no fabricated agents, graphs, scores or checkpoints.

Default data location: `%USERPROFILE%\.autonomy-lab` on Windows and `~/.autonomy-lab` on Linux. Override with `python run.py --data D:\AutonomyData`. The SQLite database, checkpoint weights, snapshots of actions/screens and local memories live there. Full VM disks live in the hypervisor's configured location. The application does not automatically prune logs or disk images; monitor SSD free space.

## First reproducible smoke test (does not measure intelligence)

- In **Task studio**, generate a procedural task, select `Restricted file workspace`, `Evaluation`, and `Procedural reference`, set count to 2, then launch. Inspect the two episodes. Reference actions are executed against actual isolated filesystem workspaces. These are not graphical VMs, and the dashboard explicitly reports no desktop capture. The reference policy is deterministic software, not a neural model.
- In **Model training**, initialize `student-v0` with the **Smoke test** configuration (140,864 parameters), then train it into `student-v1` with 10–20 generated tasks and one epoch. This runs actual gradient descent and saves a new model checkpoint. This tiny model is only a pipeline test.
- Return to Task studio, choose student policy and `student-v1`. Launch a new evaluation. Do not expect a freshly trained tiny model to solve substantial tasks. Failed/invalid actions are recorded. Use independent verifiers to judge results.

## Real graphical computers (required for the project)

The app supports VirtualBox guests using the host's `VBoxManage` command. No Docker simulation is substituted for a configured real VM. The adapter uses Guest Additions for command execution and VirtualBox screenshots, and xdotool for real X11 keyboard/mouse actions. Screenshots are actual captures, updated approximately every 1.5 seconds while running; per-action frames are retained for replay. This is a screenshot feed, not a full-frame-rate video stream or an interactive remote desktop takeover.

### Provision guests

1. Create an Ubuntu Linux VM with Xfce/Xorg, an **unprivileged dedicated user** such as `agent`, 2–4 vCPUs, 3–5 GB RAM and a dynamically sized disk. Avoid real credentials. Install Guest Additions matching your VirtualBox release; ensure the VBox guest service is running. For GUI work, arrange an active Xorg login session (`DISPLAY=:0`, `~/.Xauthority`), and make sure xdotool works within that session. Guest login must be available at boot after a powered-off snapshot restore (e.g., an isolated disposable training user with automatic GUI login). Copy `scripts/prepare-guest.sh` into the guest and run it there, or install the listed software manually. Do not run it on the host.
2. Verify in the guest that `xdotool getactivewindow getwindowname` returns the current window. Ensure `/home/agent/agent-workspace` exists. The VM image can be configured to include browsers, office applications, code tools, local fixtures, etc.
3. Disable training VM networking, shared clipboard, shared folders, drag/drop, host filesystem mounts and device passthrough. Remove passwordless sudo and administrative rights from the agent user. **Verify isolation yourself before running model-generated actions.** The app does not enforce these hypervisor settings. Do not enable real account access in an experimental agent.
4. Power off the training base, create a snapshot named `clean`, and create separate full clones. Optional helper on the host: `powershell -ExecutionPolicy Bypass -File .\scripts\clone-guests.ps1 -BaseVM "AutonomyBase" -Count 2`. Inspect all settings manually. The script disables the first network adapter; any additional adapters must also be disabled manually.
5. In **Infrastructure**, enter the VM configurations. A sample:

```json
[
  {"name":"Autonomy-01","user":"agent","password":"your-disposable-password","snapshot":"clean","persistent":false},
  {"name":"Autonomy-02","user":"agent","password":"your-disposable-password","snapshot":"clean","persistent":false},
  {"name":"Autonomy-Personal","user":"agent","password":"your-disposable-password","persistent":true}
]
```

   Optional fields: `vboxmanage` (absolute path to VBoxManage), `workspace` (absolute guest workspace path). The persistent guest is a separate machine that is not reset at each episode. VM passwords are stored locally in the database and temporarily in a guest password file; use only disposable guest credentials. A process crash can leave the password file behind. No encryption at rest is implemented.
6. Launch a generated task in the `Real VirtualBox desktop` backend with `Procedural reference`. Confirm all checks and that real desktop frames appear. Next use a student checkpoint. Only then scale concurrency. Distinct VMs are reserved exclusively for each running episode; the agent cannot execute host shell commands.

**Important:** VM tests were not run in the build environment. The exact Guest Additions, snapshot, Xorg, VirtualBox version, display permissions and GPU settings must be verified on your machines. If guest-control fails, check the guest username/password, running Guest Additions service, clean snapshot name, and active GUI login. The supplied clone/installation scripts are convenience helpers, not a complete hardened provisioning system.

## Task studio and evaluation

An objective is preserved verbatim. Choose frozen evaluation, verified demonstration collection, or online training. The same initial files and checks are applied to each independently reset environment. Use count 2–8 subject to VM availability. An arbitrary objective may require human assessment. A model saying "done" is not success. Checks run through the host-controlled verifier specification and can examine the resulting guest file contents or guest command output. Example:

```json
[{"kind":"exists","path":"report.txt"},{"kind":"contains","path":"report.txt","value":"Results"},{"kind":"absent","path":"temporary.txt"}]
```

Additional checks: `equals` exact text, `sha` SHA-256 digest, and `command` (trusted user-defined guest command whose stripped stdout must equal `value`). `command` checks must be chosen by a trusted operator. Guest actions can tamper with guest applications or environment state; command-based verification is not adversarially hardened, and the evaluator must be improved before untrusted high-stakes use. There is no universal automatic verifier for arbitrary natural-language goals. If no checks exist, mark the episode unverified, then manually grade it with a reason. Error, stopped, and interrupted are distinct from ordinary failure. A manual grade is labeled and is not used as an autonomous verified demonstration.

Agent inspector displays actual model-generated action text, observations and screenshots. Generated actions are not a claim of access to private neural reasoning. The app supports pause/resume/stop at action boundaries. It does not kill already executing GPU/guest commands instantly. A separate manual-takeover control is not implemented; use the hypervisor's desktop console and keep externally assisted episodes out of training.

## Training pipeline

All student weights initialize randomly. The architecture is a decoder-only transformer with RMSNorm, RoPE, grouped-query attention, SwiGLU, weight tying, byte-level tokenizer, patch-based learned image encoder, and cached autoregressive inference. The current presets are ~0.14M, 13.0M, 101.6M and 290.7M parameters. The legacy byte tokenizer is supported; v0.2 adds a locally trained byte BPE tokenizer for new checkpoints. Image patches use reduced-resolution input, so fine-grained visual text is a major unproven limitation. The included visual encoder is random-initialized and learned only from recorded screen-conditioned trajectories; it does not use inherited visual weights.

- **Supervised:** generated reference trajectories are executed and verified before use. Train with optional local UTF-8 technical/language corpus (line chunks) and successful demonstration episodes. For expert traces, run `Verified demonstrations` with a compatible local Ollama teacher (configure the endpoint/model; it must support the supplied images for real VM tasks unless `teacher_vision:false` is set via API). Use only data with suitable licenses. The generator currently contains five training families and one held-out composed family. This narrow built-in curriculum is **not** a comprehensive language or computer-use corpus. A large, diverse pretraining corpus and more real application task families are required for Dots-like capability.
- **Online training:** select `Online policy training`, student, and at least two agents with identical tasks. The server collects sampled token trajectories, computes group-normalized terminal rewards from check fractions, and performs a basic response-token policy-gradient update on a new checkpoint. This is a simplified on-policy relative-reward implementation, not full clipped GRPO/PPO. Equal rewards produce no update. Online groups use frozen source weights. Gradient updates occur after rollouts. Each agent has independent state, but GPU decoding is serialized on one GPU, not batched. The optimizer is initialized per training job by default; v0.2 can load saved optimizer state for supervised continuation (exact dataset/RNG replay is not implemented).
- **Repeated curriculum:** after supervised bootstrap, run `\.venv\Scripts\python.exe scripts\curriculum.py --checkpoint student-v1 --rounds 10 --agents 2 --backend virtualbox`. It launches real groups through the API, adapts the elementary difficulty from recent pass rate, and advances to new checkpoints if there is a learning signal. All agents remain visible in the app. Stop the script with Ctrl+C; an already launched group may continue until stopped in the app. This is basic automatic curriculum orchestration, not a large distributed training cluster.
- **Evaluation:** use frozen evaluation mode and the reserved composed family, which is excluded from the built-in training generator. Create additional genuinely novel tasks and applications, and ensure manually added corpora/demonstrations do not contain held-out solutions. Compare checkpoints by repeating identical task seeds, environments, checks, and budgets. Report pass@1 and constraint failures, not just training loss. No benchmark scores are claimed.

Use the small 13M architecture to test the workflow; the ~102M and ~291M models are candidates for real research. The GPU workload, throughput and memory consumption were not measured on an RTX 5080/3060. The trainer uses BF16 autocast on CUDA, gradient accumulation, and PyTorch SDPA; it uses AdamW with optional activation checkpointing; optimizer offload is not implemented. Start small, monitor Task Manager/nvidia-smi, and avoid simultaneous teacher inference on the same GPU. The bundled verified bootstrap corpus is described above; a full-scale billions-of-tokens training corpus is not included.

## Deploy to RTX 3060 laptop

Install the same application there. Copy the selected student `.pt` checkpoint from the training machine's `checkpoints` data directory to the laptop's matching directory. In Infrastructure choose that checkpoint and the dedicated `persistent:true` VirtualBox guest name. On **Personal agent**, enter an objective, run now or choose a recurring schedule. Personal mode rejects teacher/reference policies and non-VM workspaces. It retains files across tasks, stores memory in SQLite, allows memory search/write and scheduling actions, and preserves the episode record for continuation. A user can continue an interrupted or clarification-blocked objective in its existing VM via the inspector. Scheduled jobs survive restarts; interrupted in-progress objectives are marked interrupted rather than automatically replaying uncertain side effects. The app must be running for scheduled work. Optional `scripts/register-startup.ps1` registers a Windows logon task; keep the machine powered on and configure sleep appropriately.

This is not currently a complete Dots equivalent: there are no first-party email/calendar/cloud integrations, no automatic monitoring of arbitrary external events, no hardened permission/approval broker for arbitrary network actions, no built-in remote access, no user-facing natural conversation or rich chat history beyond objectives, no verified general intelligence, and no proven long-horizon unattended completion. Inference is local; network access for actual web work, if permitted, is a separate consideration. Do not give this experimental system real credentials, host access, payment access, or access to important files. Guest network permissions and external side effects are not mediated by a comprehensive broker. The model must be trained and validated before safe deployment.

## Tests and validation

Install `pytest` in the virtual environment, then `python -m pytest -q tests`. `node --check static/app.js` validates JavaScript syntax if Node is available.

The original build-time CPU tests exercised procedural reference generation and verifiers (80 randomized seeds), workspace containment, supervised gradient updates, checkpoint round-trip, policy-gradient update, image-conditioned forward pass, cached decoding parity, two concurrent episodes, deliberate failure, local persistence, and HTTP endpoint flow. Chromium browser navigation was blocked by the build environment's policy. CUDA, VirtualBox, Windows startup and GUI control were not tested. Do not infer full application readiness or model capability from these tests.

## Repository layout

- `autonomy/model.py` — from-scratch model and trainers
- `autonomy/environments.py` — real VirtualBox and restricted workspace adapters
- `autonomy/tasks.py` — procedural tasks and verifiers
- `autonomy/lab.py` — agent lifecycle, training coordinator, persistence and scheduler
- `autonomy/server.py` — local HTTP API
- `static/` — app frontend
- `scripts/` — provisioning, repeated curriculum and startup helpers
- `tests/` — executable unit/integration checks

## Success criterion

The project succeeds only when a randomly initialized, locally deployed model reliably understands unfamiliar instructions, autonomously operates a real private computer, maintains and resumes long-duration objectives, handles unexpected errors, and proactively works within user-authorized boundaries on the original laptop. Passing the built-in file exercises or launching this application does not meet that criterion. Train and evaluate against external desktop tasks such as OSWorld, novel applications and realistic persistent workloads, with explicit security and resource constraints. If it cannot meet the original objective, record that as failure, not a redefinition of success.
