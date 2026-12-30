<p align="center">
  <img src="docs/logo.png" alt="EVE MoMa logo" width="220">
</p>

<h1 align="center">EVE Motor Market</h1>

<p align="center">
  <b>Plan your builds. Find good deals. See your real profit.</b><br>
  A free Windows app for EVE Online players who build and trade - with one character or with thirty.
</p>

<p align="center">
  <a href="https://github.com/PeanutMotor/eve-motor-market/releases/latest"><b>Download</b></a>
  &nbsp;·&nbsp;
  <a href="https://discord.gg/Atuqe6c2Rj"><b>Discord</b></a>
  &nbsp;·&nbsp; Windows 10 or later &nbsp;·&nbsp; English and German
</p>

![Portfolio: all your items, their margin and your total assets](docs/screenshot-portfolio.png)

## <img src="docs/icons/build.svg" width="40" align="absmiddle" alt=""> Build

### Plan a build
Pick a ship or module and how many you want. You see what to build, what to buy, what it costs and what you earn. Things you already own are counted.

![Build plan with cost, profit, margin and build time](docs/screenshot-build-plan.png)

### Know who builds what
The run planner spreads all jobs over your characters. When you start a job in EVE, it gets its dot in the plan.

![Run planner: jobs per character, step by step](docs/screenshot-run-planner.png)

### See all your jobs
One page for all characters: what is running, what is ready and where you have free slots.

![Industry jobs of all characters](docs/screenshot-industry-jobs.png)

### Find out which blueprints pay off
All your blueprints with cost, profit and profit per hour.

![My blueprints with profit per item](docs/screenshot-my-blueprints.png)

### Keep several plans side by side
Each plan keeps its own material, so you do not plan the same stack twice.

![Two build plans with profit, margin and build time](docs/screenshot-my-build-plans.png)

## <img src="docs/icons/trade.svg" width="40" align="absmiddle" alt=""> Trade

### Day trading
Buy and sell in the same hub. A rating shows which items are worth your time.

![Daytrade: deals with margin and rating](docs/screenshot-daytrade.png)

### Trade between hubs
Buy in Jita, sell in Amarr, or any other route. Freight, tax and fees are already taken off.

![Regional trading from Jita to Amarr](docs/screenshot-regional-trading.png)

## <img src="docs/icons/more.svg" width="40" align="absmiddle" alt=""> And also

- **Shopping list** and **sell list** you can copy straight into EVE
- **Order update** shows which of your orders were outbid or undercut
- **Profits** shows what you really earned
- **Firesales** finds cheap public contracts
- **Doctrines** shows which fits your hub can supply and what is missing
- **Stock locations** shows where your material is
- A **?** button explains the page you are on, step by step

## <img src="docs/icons/start.svg" width="40" align="absmiddle" alt=""> Start

1. Download `EVE-Motor-Market-<version>-setup.exe` from [Releases](https://github.com/PeanutMotor/eve-motor-market/releases/latest) and run it.
2. Windows warns you because the file is not signed: click "More info", then "Run anyway".
3. Link your character with the EVE login. The app loads the recipe data once (about 140 MB). Done.

## <img src="docs/icons/data.svg" width="40" align="absmiddle" alt=""> Your data

Everything stays on your computer, in `%APPDATA%\EVE Motor Market`. The app only reads your EVE data; the one thing it can do in your game is open an item window. It never sees your password.

It talks only to `login.eveonline.com`, `esi.evetech.net`, `images.evetech.net`, `www.fuzzwork.co.uk` (recipe data) and `api.github.com` (update check).

## <img src="docs/icons/source.svg" width="40" align="absmiddle" alt=""> Source code

The full source is here (GPL-3.0). `run.bat` starts it (Python 3.12 or newer), `build.bat` builds the app. More than 15'000 automatic checks guard the numbers: `python pruefe.py`.

---

<sub>The screenshots show version 1.2.0 with example characters and example assets. Not a CCP Games product, not endorsed by CCP. The developer has signed the EVE Online Developer License Agreement. EVE Online and all related trademarks belong to CCP hf.</sub>
