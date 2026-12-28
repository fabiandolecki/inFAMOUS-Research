# inFAMOUS Research

Development archive for Aftershock and Empire City research on the PS3 release BCUS98119.

## Start here

- [Aftershock design](inFAMOUS-Aftershock-Design-Bible.md) describes planned features.
- [Implementation status](aftershock-mod/STATUS.md) tracks what has been tested.
- [Failed experiments](aftershock-mod/FAILED_EXPERIMENTS.md) records approaches to avoid repeating.
- [Python tools](aftershock-mod/tools) and [tests](aftershock-mod/tests) preserve the research workflow.
- [Toolkit notes](inFAMOUS-Modding-Toolkit/RESEARCH.md) cover tool selection and compatibility.

## Progress

| Area | Last recorded result | Next check |
| --- | --- | --- |
| Empire City | 10,506 unique non-calibration matches | Review 561 remaining surface samples |
| Testing | 34 tests passed at the December 25 checkpoint | Repeat with local fixtures |

[Change history](CHANGELOG.md)

This is a selected source snapshot. Some scripts and document links depend on local configuration, captures, reports or installed tools. Keep those files, game data, private assignments and credentials outside this repository. Review each future change before staging.

For map research, start with [collision and model placement](COLLISION.md).

## Local setup

Start with the [toolkit setup](https://github.com/fabiandolecki/inFAMOUS-Modding-Toolkit#local-setup). Run Aftershock scripts from the aftershock-mod directory. The toolkit subfolder here contains historical notes and selected scripts. Use the standalone repository for the complete inventory command.

### Sign artwork

Install Pillow with `python -m pip install Pillow`. The renderer looks for Arial Bold under the Windows Fonts folder. To choose your own copy, set `$env:AFTERSHOCK_FONT = (Resolve-Path ./local/arialbd.ttf).Path` before running the script. Do not commit font files.
