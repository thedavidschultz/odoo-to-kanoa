# Contributing

Corrections and improvements to the tutorial are welcome.

## Good contributions

- Fixes to a chapter that is unclear, wrong or out of date.
- Fixes to a script, BPMN or schema, with a note on how you tested it.
- Another component version that you have run the flow on, with what you changed.

## Before you open a pull request

- Keep the repository free of real host names, credentials and customer data. Use the `example.com`
  hosts and the default lab credentials already in the files.
- Keep comments in code to what the code does, and explain a design choice only where it helps a reader
  learn.
- For a BPMN change, open the file in Camunda Modeler, deploy it, and check that the flow it belongs to
  still works ([chapter 10](docs/10-testing.md)). Flow elements must come before text annotations in the
  XML, or Zeebe refuses the deploy.
- For a schema change, update the schema in `camunda/schemas/` **and** the copy embedded in the BPMN
  task that uses it.
- For a documentation change, check that links and file paths still resolve.

## Questions

Open an issue.
