# Report: what is there, what is unproven, what is left

1. One table: each item of step 3 and each language server → `ok` | `created` | `differs (left as is)` | `missing (settled in step 2)` | `unverified: <why>`. Under it, the difference of each item that `differs`. For a command file or the rule file, say also what to do: a line that only the template has is new there, so copy it over, `<arch dir>` filled, unless the owner left it out on purpose.
2. Placeholders still open: every `<…>` left in the config, the command files, the rule file and the presets. What stays by design: `templates/README.md`.
3. Findings: the structure count by rule and the lint count apart; what is on the known list, or that there is none.
4. Unproven by any run of this command: that the three commands and the agent are found and the rule file is loaded. The owner sees it in a new session: `/dp-arch-plan` is offered there, and the session knows the lines of the rule file.
5. Left to do by hand, only what applies:
   - a language server that is missing: the install steps of `layout.md` § Language server;
   - in each other clone or worktree: the link, when it is git-ignored, and the commit hook; on each other host: § Install of the common repo's `README.md`;
   - a preset that was not verified (`presets/README.md`, column "Verified");
   - the card lines whose preset was not adopted: until then review alone holds such a design rule, and nothing holds such a code convention;
   - an import rule that still stands in the kinds and in a tool: the line in the map that says which gate holds it (`structure.md` § 6);
   - commits left open.
6. What comes next: `/dp-arch-plan <goal>` for the first change of structure. The map, a flow doc, a card and the known list are written when first needed, none by set-up.
