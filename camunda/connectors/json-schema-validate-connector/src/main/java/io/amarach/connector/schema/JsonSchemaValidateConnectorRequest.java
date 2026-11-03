package io.amarach.connector.schema;

/**
 * Input variables bound from the task's input mappings.
 *
 * schema:  the JSON Schema, as a JSON object or as JSON text.
 * payload: the document to validate, as an object or as JSON text.
 */
public class JsonSchemaValidateConnectorRequest {

  private Object schema;
  private Object payload;

  public Object getSchema() {
    return schema;
  }

  public void setSchema(Object schema) {
    this.schema = schema;
  }

  public Object getPayload() {
    return payload;
  }

  public void setPayload(Object payload) {
    this.payload = payload;
  }
}
