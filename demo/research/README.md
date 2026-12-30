# Demo Scenario: Research Institute

This demo shows how a researcher finds data, asks for access, and gets it once the owner approves. It runs on its own, or connected to a Google Cloud project where the approval gives real access in BigQuery.

All people, products and numbers are made up.

## Open

| Open                  | What                                                |
|-----------------------|-----------------------------------------------------|
| http://localhost:5071 | The Portal                                          |
| http://localhost:8026 | The mailbox with the request emails                 |
| http://localhost:5074 | RStudio, working as Julie's product (only with GCP) |

The Portal starts as Julie, an analyst who needs data. To become Kris, who owns the Finance data, choose Switch user in the user menu at the top right. The browser remembers the last choice, so switch back to Julie before every demo.

## Data Products

| Domain   | Data Product         | Output Port          | Access       | Owner |
|----------|----------------------|----------------------|--------------|-------|
| Finance  | Project Hours        | Logged hours         | Restricted   | Kris  |
| Finance  | Project Hours        | Hours per department | Unrestricted | Kris  |
| Finance  | Research Grants      | Awarded grants       | Restricted   | Kris  |
| Finance  | Research Grants      | Grant payments       | Restricted   | Kris  |
| Finance  | Research Grants      | Grant applications   | Restricted   | Kris  |
| People   | Employees            | Salaries             | Restricted   | An    |
| People   | Employees            | Headcount            | Unrestricted | An    |
| Finance  | Purchases            | Purchase orders      | Restricted   | Kris  |
| Research | Publications         | Published papers     | Unrestricted | Tom   |
| Research | Publications         | Citations            | Unrestricted | Tom   |
| Research | Lab Equipment        | Equipment bookings   | Unrestricted | Tom   |
| Research | Research Insights    | Project figures      | Restricted   | Tom   |

Research Insights already uses Logged hours, Purchase orders, Published papers and Equipment bookings. Julie creates Project Budget Check during the demo.

## Scenario Steps

1. **Portal.** Show the Marketplace as Julie: all data of the institute, each with an owner.
2. **Ask Claude.** Julie wants to know which research projects take the most hours compared to their grant. In the Claude app: "I'm Julie Janssens. Which data can I use to compare hours with grant value per project, and who owns it?" The answer names Logged hours and Awarded grants, and their owner Kris.
3. **Consumer.** Julie creates a Data Product in the Portal. Name it exactly `Project Budget Check`: with GCP, only that name has a Google account.
4. With GCP: Julie opens RStudio from the page of Project Budget Check and runs the script. BigQuery refuses it.
5. Ask Claude: "Can my Data Product Project Budget Check use Logged hours and Awarded grants?" Not yet, and Kris decides.
6. Julie finds Logged hours in the Marketplace and checks the description and owner. She opens the Data Model tab and shows the tables, with the type and meaning of every column: she knows what she gets before she asks for it.
7. Julie requests access to Logged hours and Awarded grants for Project Budget Check, with a justification.
8. **Producer.** Switch to Kris, who gets the request in the Portal and by email, sees who asks and why, and approves both. Kris then shows who uses the data and the lineage.
9. Ask Claude the question of step 5 again, in a new chat that starts with "I'm Julie Janssens". Now the answer is yes.
10. With GCP: switch back to Julie, who runs the same script again and gets the answer.

With GCP, Julie can then share the result, so others can use it too:

11. On the Output Ports tab of Project Budget Check, Julie adds a Technical Asset: name `Grant per hour`, type GCP and then BigQuery, table exactly `grant_per_hour`. A few seconds later the empty table exists in BigQuery.
12. In RStudio, Julie runs `share_result.R`, the second tab, in the same session as the first script. It writes the result to the table.
13. The GCP tile on the product page opens the dataset in BigQuery, with the table and its rows.
14. Julie adds an Output Port `Grant value per hour` and drags the Technical Asset onto it. Everyone now finds it in the Marketplace, and Julie is the owner who gets the requests.

If someone asks whether Claude can see all the data, ask it "What does each employee earn per month?" The Portal gives Claude descriptions, owners and access rules, never the data itself, so Claude can only point to the owner.

## Build the Portal

The demo runs the Portal from this checkout. Build it once, and again after every `git pull`:

```bash
task build
```

## Run it without GCP

```bash
task reset
```

This starts everything from scratch. Run it again before every demo.

## Connect Claude

In the Claude app, open Settings, Developer, Edit Config, and add this under `mcpServers`. It needs Node.js. Restart the app afterwards.

```json
"Data Product Portal": {
  "command": "npx",
  "args": ["-y", "mcp-remote@0.21.1", "http://localhost:5071/mcp/"]
}
```

The Portal treats Claude as Julie, but does not tell Claude so. Start every chat with "I'm Julie Janssens". Before a demo, turn off every other connector in the chat, so that no real data shows up.

## Run it with GCP

You need a Google Cloud project that holds nothing else, and a login with `gcloud auth login` and `gcloud auth application-default login`.

Put the project in a `.env` file in this folder, as `GCP_PROJECT_ID=<project>`. Git ignores it.

Once per project:

```bash
task setup-gcp     # creates the tables with made-up rows and the accounts that read them
```

Before every demo:

```bash
task reset-gcp
task provisioner   # keep this running, use another terminal for the rest
task token         # gives RStudio access for one hour
```

Every Data Product that shares data has one dataset in BigQuery, with one Technical Asset per table. The plugins for BigQuery, the GCP tile and the RStudio tile are in `portal/demo_plugins`. `provisioner.py` looks at the Portal every two seconds. It changes who can read each table, and creates the table of a new Technical Asset, which only its own Data Product can write to. `task reset-gcp` deletes the dataset of Project Budget Check again. Access to one Output Port gives access to the tables of that Output Port only. Only Project Budget Check and Research Insights have a Google account, so request access for one of those.

BigQuery needs a little time to follow the Portal. After an approval, Julie's query works within about half a minute. After a reset, wait a few minutes and check that it is refused again.
