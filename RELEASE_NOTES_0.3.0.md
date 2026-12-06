# oathline-guard 0.3.0

**Breaking: resource and prompt reads are refused unless your list names them.** In 0.2.0 a server's resources and prompts passed
to it whatever `reads.json` said. In 0.3.0 a resource read passes only when the list's `"resources"` names that exact URI, and a
prompt only when `"prompts"` names that exact prompt name. Any other is refused, not held: the agent gets an error that ends
"Nothing was sent to the server.", and there is no yes to give.

**To keep a resource or a prompt working, list it:**

    {"server": "db", "reads": ["list_databases", "list_tables"], "resources": ["file:///reports/today.csv"], "prompts": ["summarise"]}

With no `"resources"` (or `"prompts"`) entry, none of that kind passes and the guard does not offer it to the client.

**The limit:** once one resource (or one prompt) is listed, the listings pass whole: every name, URI and description the server
has, listed or not. A listed prompt is sent with the agent's own arguments.

Tool calls are as in 0.2.0: those on your list pass, every other one waits for a coded yes in the approve window, and the yes runs
exactly what was shown, once. Still on Oathline Core 0.3 (`oathline>=0.3.0,<0.4`).

The SHA-256 of each file attached to this release is on the release page, not in the package.
