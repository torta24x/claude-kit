# Shared background grid
- File: grid.css. One grid for every view: 40 px major + 8 px minor lines.
- Themes (3): set data-theme on <html>.
  - dark: night, #101418
  - light: day, #fbfcfd
  - warm: paper, #f7f1e6, brown lines
  - none: follows the OS (day or night)
- Use: link grid.css, put class g-page on body or on any view. g-canvas = alias, same grid.
- Copy into a repo: bash ~/code/claude-kit/install.sh grid <repo path>
