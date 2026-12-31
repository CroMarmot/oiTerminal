# v0.3.0.1

2026-12

- Use Codeforces submission status enum from yxr-codeforces-core 0.0.3.3 and keep polling while submission is running
- Check Codeforces login state via homepage instead of `/enter`
- Fail fast on Cloudflare bypass HTTP errors and add timeouts for direct requests


# v0.2.1

2022-08

- add using threading for problems fetching again
- support cookie auto save load(lib and for codeforces, for specific user)
- support test account after config account
- replace cli library from `argparse` to `click`, rich for print, support codeforces cookie.rcpc
- replace argparse with click, reconstruct command line design
- replace some print with rich
- use `pyproject.toml` and provide cli script tool


