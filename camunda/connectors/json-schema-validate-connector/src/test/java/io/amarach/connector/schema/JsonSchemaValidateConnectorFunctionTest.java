package io.amarach.connector.schema;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.camunda.connector.api.error.ConnectorException;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class JsonSchemaValidateConnectorFunctionTest {

  private static final String SCHEMA =
      """
      {
        "type": "object",
        "required": ["BODID", "qty"],
        "properties": {
          "BODID": {"type": "string"},
          "qty": {"type": "number"}
        }
      }
      """;

  private static ConnectorException rejected(String schema, Object payload) {
    return assertThrows(
        ConnectorException.class, () -> JsonSchemaValidateConnectorFunction.validate(schema, payload));
  }

  @Test
  void validPayloadReturnsValidTrue() {
    Map<String, Object> result =
        JsonSchemaValidateConnectorFunction.validate(SCHEMA, Map.of("BODID", "a", "qty", 3));
    assertEquals(true, result.get("valid"));
  }

  @Test
  void missingRequiredPropertyIsReportedWithItsName() {
    ConnectorException e = rejected(SCHEMA, Map.of("qty", 3));
    assertEquals("SCHEMA_INVALID", e.getErrorCode());
    assertTrue(e.getMessage().contains("BODID"));
  }

  @Test
  void wrongTypeIsReportedWithThePropertyName() {
    ConnectorException e = rejected(SCHEMA, Map.of("BODID", "a", "qty", "three"));
    assertEquals("SCHEMA_INVALID", e.getErrorCode());
    assertTrue(e.getMessage().contains("qty"));
  }

  @Test
  void payloadGivenAsJsonTextIsParsed() {
    Map<String, Object> result =
        JsonSchemaValidateConnectorFunction.validate(SCHEMA, "{\"BODID\":\"a\",\"qty\":3}");
    assertEquals(true, result.get("valid"));
  }

  @Test
  void payloadThatIsNotJsonIsRejectedAsSchemaInvalid() {
    ConnectorException e = rejected(SCHEMA, "not json");
    assertEquals("SCHEMA_INVALID", e.getErrorCode());
  }

  @Test
  void missingPayloadIsRejectedAsSchemaInvalid() {
    ConnectorException e = rejected(SCHEMA, null);
    assertEquals("SCHEMA_INVALID", e.getErrorCode());
  }

  @Test
  void schemaTextThatIsNotJsonIsADefinitionError() {
    ConnectorException e = rejected("{} trailing text", Map.of());
    assertEquals("INVALID_SCHEMA_DEFINITION", e.getErrorCode());
  }

  @Test
  void missingSchemaIsADefinitionError() {
    ConnectorException e = rejected(null, Map.of());
    assertEquals("INVALID_SCHEMA_DEFINITION", e.getErrorCode());
  }

  @Test
  void emptyObjectSchemaAcceptsAnything() {
    Map<String, Object> result = JsonSchemaValidateConnectorFunction.validate("{}", Map.of("any", 1));
    assertEquals(true, result.get("valid"));
  }

  @Test
  void draft07SchemaIsHonoured() {
    String schema =
        """
        {"$schema": "http://json-schema.org/draft-07/schema#",
         "type": "object",
         "properties": {"state": {"enum": ["a", "b"]}}}
        """;
    ConnectorException e = rejected(schema, Map.of("state", "c"));
    assertEquals("SCHEMA_INVALID", e.getErrorCode());
  }

  @Test
  void aLongErrorListIsTruncated() {
    StringBuilder required = new StringBuilder();
    for (int i = 0; i < 12; i++) {
      required.append(i == 0 ? "" : ",").append("\"p").append(i).append("\"");
    }
    String schema = "{\"type\":\"object\",\"required\":[" + required + "]}";
    ConnectorException e = rejected(schema, new HashMap<String, Object>());
    assertTrue(e.getMessage().contains("more"));
  }
}
