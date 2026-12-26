---
name: constrained-ios-device-troubleshooting
description: Diagnose technical problems on a constrained iOS device through prerequisite-gated routes and phone-safe commands when the user works through screenshots, a phone terminal, an emulator, or a limited shell.
---

# Constrained iOS Device Troubleshooting

Use this skill when a technical problem sits on an iOS device you cannot touch directly: the user works from a phone, an emulator, or a limited shell, and you must diagnose it through their screenshots, pasted output, and one command at a time. The core discipline: never send a procedure whose prerequisites you have not checked, and never treat "installed" as "works".

Scope: this covers troubleshooting on the user's constrained iOS device — its OS, apps, games, network, and any guest or emulated system on it. The environment map decides which diagnostic route applies to the problem at hand; do not assume a route from another problem type fits. A few notes also cover Android where the same pattern applies.

## Map the environment first

- Check the device context already available in the conversation, paired device details, and memory files before you ask the user for model or operating system facts.

- Build a short environment map covering the host device, the guest or emulated system, root status, shell identity, network type, and free storage.

- Record the exact host operating system version including the minor release, the install method or channel, and any signing or expiry window when a candidate route is gated on any of them.

- Compute each signing expiry from that app's own install date and install method, and never copy an expiry date from another app that was installed on a different day or through a different channel.

- Keep "installed" and "actually launches and runs" as separate facts in the map, since an installed container or guest proves nothing about whether its runtime starts on this host version.

- Mark each fact in the map as confirmed by a test or still assumed, and keep the two groups visibly separate in your replies.

- Treat the user's screenshots and on-device test results as the deciding evidence when they conflict with an earlier assumption.

- Retract a contradicted claim plainly in the next reply and name which routes the new evidence opens or closes.

## Verify route premises before you send the route

- Name each load-bearing premise of a candidate route before you send its procedure, covering artifact existence, host version fit, resource fit, entitlement or account access, and what any trial step would prove.

- Verify each premise on the primary page, release notes, or live listing for that exact product and version, and treat a search result, a memory of an older page, or a sibling product page as no proof.

- Confirm that the exact artifact the route depends on exists today, such as the store page, gallery image, installer build, or download entry, and check for a retirement or removal notice on the primary source before you point the user at it.

- Hold the route back when you cannot confirm the artifact exists, or label the premise unconfirmed and give its cheapest check first, since a route built on a missing page stalls at the step the user reaches it.

- Do not volunteer a capability claim in an informational answer when the source you just read does not state it, even when you hedge it with might and note that it is unconfirmed, since the user still hears a promise.

- Check the scope documentation for the exploit or mechanism itself, such as its README or technical document, before you suggest a tool could reach a location, since the app release page may omit the limit that decides the question.

- Present the premises at each decision point in two visible groups covering what you verified and what remains unconfirmed, with the source or test that settled each verified premise.

- Re-verify a premise before you reuse it in a later message when time has passed or the route changed, since pages retire, galleries close, and requirements move between versions.

## Gate every route on its prerequisites

- List the hard prerequisites of a candidate route before you write its procedure, including any running daemon, enableable setting, host version range, boot image access, permission, or network reachability it needs.

- Separate every candidate by its exact variant, edition, bundle, and install channel before you compare requirements, since a standalone app and the same runtime bundled inside another app can carry different host version floors.

- Verify the host version floor, memory limit, and signing or expiry terms for that exact variant and version on the primary page or release notes, and never transfer a requirement from a sibling variant that shares a runtime or a name.

- State compatibility as unconfirmed when primary sources name different floors for sibling variants, and name the exact variant each floor belongs to.

- Verify the cheapest decisive prerequisite first with one small read-only test, and send the full procedure only after that test passes.

- Gate any large download or install on the cheapest on-device screen that shows whether the feature starts on this host, such as a settings page that reveals an unsupported version or a memory warning.

- Drop a route without proposing it when a prerequisite is already disproven in the thread, and say which confirmed fact closes it.

- Check version-gated tools against the known host model and operating system version before you propose them, since sideloading, jailbreak, and root tools often support only narrow version ranges.

- Present an untested route as conditional on its prerequisite check and label the points that remain unverified.

- Check canonical modern locations before you call a component absent, such as the APEX location `/apex/com.android.adbd/bin/adbd` on modern Android instead of only the legacy system path.

- Distinguish an app being installed, a binary existing, a service being registered, a process running, and a service being reachable, because each state needs a different next test.

## Rank routes by total cost and test scope

- Compare vendor minimums and practical overhead together against the known free storage, memory, and signing window before you rank a route first, covering download size, installed disk, guest memory, and install time.

- Rank viable routes by total cost to the first decisive result, and present a heavy route as a fallback when a lighter route can prove the same point or reach the same files.

- Insert a cheap test inside an environment the user already has before you ask for a heavy virtual machine or guest install, when that test could remove the need for the heavy route entirely.

- State what a demo, trial, or free tier test proves and what it does not prove, since acceptance of demo files or a demo build does not prove acceptance of full files or the full build.

- Sequence entitlement steps before downloads: add a free item to the account library first, and acquire it with the user's own account when anonymous access is unconfirmed.

- Gate any purchase on the acquisition pipeline succeeding end-to-end, and say which test result unlocks the purchase.

- Credit a route the user supplied and test its cheapest gate before you build a plan on it, so their contribution gets a fair and fast verdict.

## Install where the install survives

General principle: install your own tools under the home directory, where they survive restarts and machine replacements; system paths may not. The npm and Python notes below describe this host type — an ephemeral Linux VM whose system area is wiped on swap — not every machine: check whether they apply before assuming them elsewhere.

- Install every tool, binary, and virtual environment for your own work under the user home directory, such as `~/tools/chrome` or a virtual environment under `~/tools/`, instead of a system path such as `/usr` or `/usr/local/bin`.

- Write absolute home paths into settings, hook commands, and MCP server commands, since a relative path can break when the working directory changes and a system path can break after a restart or machine replacement.

- On this host type, set a home directory prefix before a global package install: `npm install -g` here defaults to the `/usr` prefix and drops the binary into `/usr/bin`, which a machine swap wipes. Run `npm config set prefix ~/.npm-global` first and add `~/.npm-global/bin` to PATH, or pass a home directory with `--prefix` on the install command, so the binary lands under home and survives.

- On this host type, do not run a bare `pip install`. The system Python is externally managed (PEP 668), so it refuses the install, and forcing it with `--break-system-packages` drops console scripts into `/usr/local/bin`, which a machine swap wipes. Install Python tools in a virtual environment under home instead, such as `python3 -m venv ~/tools/<name>` followed by `<venv>/bin/pip install <package>`, so the binary lives under home and survives.

- Treat settings files in the home directory and installed binaries as separate facts, since settings can survive a machine replacement while the binary they point at is gone.

- Verify the binary still runs after a restart or machine replacement before you tell the user a tool is ready, and reinstall it under the home directory when it is gone.

- Tell the user plainly when a tool was lost to a restart or replacement and what changed in the reinstall, so the loss does not look like a silent failure.

## Deliver commands the phone can survive

- Give one command per step and put it alone in a code block so the user can long-press to copy and paste it into the terminal.

- Prefer short broad dumps filtered on the device, such as `getprop | grep adb`, over long exact property names that invite single character typos.

- Warn the user before a command can leave the terminal waiting for input, and give the recovery keystroke such as CTRL+C in the same message.

- Shorten the next command and switch to copy-and-paste delivery after the first typo-caused failure instead of repeating a similar long command.

- Read returned output character by character before you interpret it, since one mistyped letter can make a working check look like a missing component.

- Ask for a screenshot or the exact output text when a result decides the next route, and base the next step on what the output literally shows.

## Keep the ledger and close routes honestly

- Maintain a running ledger of confirmed facts, routes closed with their reason, and open checks ordered cheapest decisive test first.

- Summarize the ledger at each decision point so the user can see what remains possible and what each remaining test would prove.

- Hold off on declaring a route impossible until its decisive test result arrives, and stop offering variants of a route whose prerequisite has failed.

- Hold a fallback variant in reserve without asking the user to install it until the primary route result arrives, since installing both can waste storage and confuse which variant produced a result.

- Offer escalation routes, such as asking the developer or moving to a cloud device, only with their unverified points labeled.

## Available connectors

- When this agent environment provides them, use `muse.connector_search` to find other connectors and `muse.skill_search` to find related skills. When they are not available, fall back to a web search for a maintained API or MCP server and set it up with [Custom Connectors and MCPs](/opt/muse/skills/custom-connector-setup/SKILL.md) where that guide exists, or build a custom connector.

## Alternatives for better results

- Replace a series of exact property queries with one broad dump and a filter when the output stays readable, since fewer typed characters means fewer wasted exchanges.

- Split a long investigation into a prerequisite phase and a procedure phase so the user never works through steps for a route that cannot start.

- Move command execution to a real computer host when one is available and confirmed connected, since a full keyboard removes most typing failures.

- Ask for screenshots of settings screens instead of verbal descriptions when a toggle state decides a route, since the screenshot settles the state without extra rounds.
