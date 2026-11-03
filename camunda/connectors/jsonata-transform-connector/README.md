# JSONata Transform connector

Outbound connector for Camunda 8 that evaluates a JSONata expression against an input payload and
returns the result.

- Task type: `io.amarach:jsonata-transform:1`
- Inputs: `expression` (the JSONata text, a literal string, not FEEL) and `payload` (a FEEL
  expression resolving to the data to transform)
- Result: whatever the expression evaluates to
- Failures:
  - `JSONATA_PARSE_ERROR`: the expression is not valid JSONata
  - `JSONATA_EVAL_ERROR`: the expression failed against this payload

The connector contains no business logic. Every data mapping lives in the expression, in the BPMN.

## Build and install

```bash
mvn clean package
cp target/jsonata-transform-connector-1.0.0.jar <c8run>/custom_connectors/
cp element-templates/jsonata-transform-connector.json <project>/.camunda/element-templates/
```

`mvn clean package` produces a shaded jar that bundles the JSONata engine
([dashjoin/jsonata-java](https://github.com/dashjoin/jsonata-java)) but not `connector-core`, which
the Connector Runtime provides. Restart the Connector Runtime and Camunda Modeler; the runtime logs
connector load errors at startup.

`version.connectors` in `pom.xml` must match the minor version of your Connector Runtime (8.8.x).

If a deployed run fails with a `NoSuchMethodError` on a `com.fasterxml.jackson` class, the bundled
JSONata library and the runtime carry different Jackson versions. Check `mvn dependency:tree`, and
relocate the conflicting package with a `<relocations>` block in the shade plugin configuration.

## Use in a process

1. Add a service task and apply the **JSONata Transform** template.
2. **JSONata Expression**: paste the expression text.
3. **Input Payload**: a FEEL expression, for example `=odooPayload`.
4. **Result Variable** and **Result Expression**: for example `resultVariable` `b2mmlResult` with
   result expression `=response`.

To handle failures separately, attach error boundary events for `JSONATA_PARSE_ERROR` or
`JSONATA_EVAL_ERROR`. A parse error is a mistake in the expression; an evaluation error means the
payload did not have the shape the expression expects.
