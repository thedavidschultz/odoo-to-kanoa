# JSON Schema Validate connector

Outbound connector for Camunda 8 that validates a payload against a JSON Schema.

- Task type: `io.amarach:json-schema-validate:1`
- Inputs: `schema` (JSON object or JSON text), `payload` (object or JSON text)
- Success result: `{ "valid": true }`
- Failure: throws `SCHEMA_INVALID` with a message listing the violations (first 10, then "and N more").
  A schema that is not valid JSON or cannot be compiled throws `INVALID_SCHEMA_DEFINITION`.
- Schema drafts 4, 6, 7, 2019-09 and 2020-12 are supported; the draft is taken from `$schema`, defaulting to 2020-12.

## Build and install

    mvn clean package
    cp target/json-schema-validate-connector-1.0.0.jar <c8run>/custom_connectors/
    cp element-templates/json-schema-validate-connector.json <Modeler element-templates folder>/

Restart c8run. The connector runtime loads the jar at startup.

## Using it in BPMN

Add an `errorExpression` task header so the connector's error becomes a catchable BPMN error:

    =if error.code = "SCHEMA_INVALID" then bpmnError("SCHEMA_INVALID", error.message, {schemaErrors: [error.message]}) else null

Attach an error boundary event with error code `SCHEMA_INVALID` to the task.
`INVALID_SCHEMA_DEFINITION` is deliberately not caught: it is a design-time mistake and should raise an incident.
