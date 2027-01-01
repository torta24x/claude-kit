# Placeholders

Files in this kit use `__NAME__` tokens for private values.
Each machine fills them from its own `overlay.env`. The kit never holds a real value.

## Overlay file

- Path: `~/.config/kit-sync/overlay.env`. Mode 600. Not in this repository.
- Format: one `KEY=value` per line. Lines that start with `#` are comments.
- Render by hand: `tools/render-placeholders overlay.env <src dir> <dst dir>`.
- A token with no key stays as it is.

## Names (11)

| Placeholder | Meaning | Rendered from key | Example value |
|---|---|---|---|
| `__HOME__` | Home folder, where `~` or `$HOME` cannot be used | HOME (default `$HOME`) | /home/user |
| `__OPS_DIR__` | Private operations folder | OPS_DIR | /home/user/ops |
| `__BUILD_HOST__` | Name or ssh alias of the build server | BUILD_HOST | build-box |
| `__BUILD_HOST_IP__` | Address of the build server | BUILD_HOST_IP | 192.0.2.10 |
| `__LAPTOP_HOST__` | Name of the laptop | LAPTOP_HOST | laptop |
| `__PRODUCT_REPO__` | Main product repository name or path | PRODUCT_REPO | product-app |
| `__DESK_URL__` | Task desk address | DESK_URL | https://desk.example.com |
| `__ARTIFACT_URL__` | A page link inside an example | not rendered | https://pages.example.com/x |
| `__OWNER__` | The person who gives the rules | not rendered | the owner |
| `__TICKET_EXCEPTIONS__` | Comma-joined list used by hooks | TICKET_EXCEPTIONS | T1,T2 |
| `__COMPANY_ROOTS__` | Comma-joined list used by hooks | COMPANY_ROOTS | /srv/a,/srv/b |

## Rules

- A hook that finds an unrendered token (a value that still starts with `__`) treats it as empty.
  The feature is off. It never crashes and never allows by mistake.
- Add a new placeholder only when you add it to this table.
- Fill-ins such as `__PROJECT__` in `repo-starter/CLAUDE.md` are not in this table. You fill them by hand.
