# Math Worksheet Generator

Generate custom math practice worksheets for any level and topic! This tool uses AI to generate problems and creates professionally formatted PDF worksheets with front and back pages.

Todo:
add these data sources
| Source           | Nature              | Best For                                      |
| ---------------- | ------------------- | --------------------------------------------- |
| MathGenerator    | Algorithmic         | Endless, randomized, rapid-fire speed drills. |
| DeepMind Dataset | Massive Static Bank | Diverse, curriculum-aligned problems (2M+).   |
| OpenSAT/GSM8K    | Human-Authored      | Realistic standardized test patterns.         |

## Features

- 🎯 **20 Levels, 79 Topics**: Levels 6A through O, from counting to differential equations
- 📚 **Topic Selection**: Choose a specific topic within each level
- 🤖 **AI Problem Generation**: Generates problems using OpenRouter.io or OpenAI
- 🧩 **Built-in Fallback**: If the AI call fails or returns too few problems, solvable problems are generated for the topic locally
- 📝 **Clear Instructions**: Every sheet says what to do ("Solve for x.", "Factor completely.", …)
- 📈 **Easy → Hard**: Generated problems are ordered by difficulty, so each sheet builds up gradually
- ✏️ **Proper Math Layout**: Vertical (column) +, −, ×; long-division bracket; stacked fractions; exponents; systems of equations
- 🔄 **Front & Back Pages**: Problems are split across a front and back page
- 📥 **PDF Preview & Export**: Preview in the browser and download as PDF

## Quick Start

**Fastest way to get started:**

```bash
make install  # Create venv and install dependencies
make setup    # Create .env from env.template
# Edit .env and set OPENROUTER_API_KEY
make run      # Start the app
```

Visit **http://localhost:5000** and start generating worksheets!

📖 **For detailed instructions:** See [QUICKSTART.md](QUICKSTART.md)

## Setup

### Using Makefile (Recommended)

1. **Clone the repository**:
   ```bash
   git clone https://github.com/mihiratto3445/kumon-worksheet-generator.git
   cd kumon-worksheet-generator
   ```

2. **Install dependencies** (creates a `venv` virtual environment):
   ```bash
   make install
   ```

3. **Set up environment** (copies `env.template` to `.env`):
   ```bash
   make setup
   ```

4. **Edit `.env` file** and configure your AI provider:

   **For OpenRouter.io (default):**
   ```
   AI_PROVIDER=openrouter
   OPENROUTER_API_KEY=your-openrouter-api-key-here
   OPENAI_MODEL=openai/gpt-4
   ```

   **For OpenAI Direct:**
   ```
   AI_PROVIDER=openai
   OPENAI_API_KEY=your-openai-api-key-here
   OPENAI_MODEL=gpt-4
   ```

   See [OPENROUTER_SETUP.md](OPENROUTER_SETUP.md) for details. An API key is required; without one the app returns an error when you generate a worksheet.

5. **Run the application**:
   ```bash
   make run
   # OR for development mode with debugger and auto-reload:
   make dev
   ```

6. **Open in browser**:
   Navigate to `http://localhost:5000`

### Manual Setup

1. **Create a virtual environment and install dependencies**:
   ```bash
   python3 -m venv venv
   venv/bin/pip install -r requirements.txt
   ```

2. **Create `.env` file** (or copy `env.template`):
   ```
   AI_PROVIDER=openrouter
   OPENROUTER_API_KEY=your_key_here
   ```

3. **Run the application**:
   ```bash
   venv/bin/python app.py
   ```

### Server Options

| Variable      | Default     | Purpose                                                                 |
| ------------- | ----------- | ----------------------------------------------------------------------- |
| `PORT`        | `5000`      | Port to listen on                                                       |
| `HOST`        | `127.0.0.1` | Interface to bind; set `0.0.0.0` only if you need access from your LAN  |
| `FLASK_DEBUG` | off         | `1` enables the debugger and auto-reload (only when bound to localhost) |

## Usage

1. Select a level from the dropdown (e.g., Level B, Level H, Level K)
2. Choose a topic within that level
3. Set the number of problems (5–50, default 10)
4. Click "Generate Worksheet"
5. Preview the PDF on the page and click "Download PDF"

## AI Model Configuration

The model is set with `OPENAI_MODEL` in `.env` (or the environment when deployed). Defaults:

- **OpenRouter:** `openai/gpt-4`
- **OpenAI:** `gpt-4`

To change it, use the provider's model name, for example:
```
OPENAI_MODEL=openai/gpt-3.5-turbo   # OpenRouter format
OPENAI_MODEL=gpt-3.5-turbo          # OpenAI format
```

For each topic, the AI is given the instruction printed on the sheet and example problems in the expected format (see `topic_problems.py`).

See [DEPLOYMENT.md](DEPLOYMENT.md) for more details.

## Deployment

This is a Flask web application (`Procfile` runs it with `gunicorn app:app`). It can be deployed to platforms such as:

- **Render**
- **Railway**
- **Fly.io** (`fly.toml` included)
- **Vercel** (serverless; `vercel.json` and `api/generate.py` included)
- **Heroku**

📖 **Full deployment guide:** See [DEPLOYMENT.md](DEPLOYMENT.md)

**Note:** PyPI is for publishing Python packages, not for deploying web applications. Use one of the platforms above for web deployment.

## Project Structure

```
kumon-worksheet-generator/
├── app.py                  # Flask web application and API routes
├── config.py               # Flask / AI provider configuration
├── problem_generator.py    # AI problem generation (OpenRouter / OpenAI)
├── topic_problems.py       # Per-topic instructions, example formats and fallback generators
├── worksheet_generator.py  # PDF worksheet layout and rendering (ReportLab)
├── image_analyzer.py       # Optional helper to extract styling from worksheet images
├── levels.json             # Levels, topics and layout style per level
├── design_spec.json        # Colors and styling used by the PDF
├── api/
│   └── generate.py         # Vercel serverless version of /api/generate
├── templates/
│   └── index.html          # Web interface
├── static/fonts/           # DejaVu Sans (for √, ≤, ∫, → and other math symbols)
├── env.template            # Template for .env
├── setup_openrouter.sh     # Creates a .env configured for OpenRouter
├── output/                 # Generated PDFs (created automatically)
└── requirements.txt        # Python dependencies
```

## Worksheet Layout

- **Header**: "MATH PRACTICE" heading, level identifier, centered topic title, time/date/name fields, score table; a page number in the footer
- **Instruction**: One line telling the student what to do, on both pages
- **Arithmetic levels (6A–F)**:
  - Whole-number +, −, × are stacked vertically with an answer line (with extra space for multi-digit multiplication)
  - Division with a 3+ digit dividend uses the long-division bracket
  - Short problems sit in a grid of 2–4 per row; preschool levels use larger print
- **Advanced levels (G–O)**: Two-column layout with room to work under each problem
- **Problem numbering**: (1), (2), etc.
- **Colors**: Dark purple (#4B2E83) for headers, black for content

## Mathematical Notation

Problems are written as single lines of text and converted when the PDF is drawn:

| Written as                  | Shown as                                    |
| --------------------------- | ------------------------------------------- |
| `47 + 38 =`, `6 × 9 =`      | Vertical column problem                     |
| `864 ÷ 24 =`                | Long-division bracket                       |
| `3/4 + 1/2 =`, `2 1/3`      | Stacked fractions and mixed numbers         |
| `(x^2 − 9) / (x + 3)`       | Stacked algebraic fraction                  |
| `x^2`, `2^(x + 1)`          | Superscript exponents                       |
| `x + y = 7 ; 2x − y = 5`    | System of equations, one equation per line  |
| `___`                       | Answer blank                                |

## License

MIT License — see [LICENSE](LICENSE). Bundled DejaVu fonts are under their own license (`static/fonts/DejaVu-LICENSE.txt`).
