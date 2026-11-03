package io.amarach.connector.schema;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.networknt.schema.JsonSchema;
import com.networknt.schema.JsonSchemaFactory;
import com.networknt.schema.SpecVersion;
import com.networknt.schema.ValidationMessage;
import io.camunda.connector.api.annotation.OutboundConnector;
import io.camunda.connector.api.error.ConnectorException;
import io.camunda.connector.api.outbound.OutboundConnectorContext;
import io.camunda.connector.api.outbound.OutboundConnectorFunction;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collectors;

@OutboundConnector(
    name = "JSON_SCHEMA_VALIDATE",
    inputVariables = {"schema", "payload"},
    type = "io.amarach:json-schema-validate:1")
public class JsonSchemaValidateConnectorFunction implements OutboundConnectorFunction {

  public static final String SCHEMA_INVALID = "SCHEMA_INVALID";
  public static final String INVALID_SCHEMA_DEFINITION = "INVALID_SCHEMA_DEFINITION";

  private static final int MAX_REPORTED_ERRORS = 10;
  private static final ObjectMapper MAPPER =
      new ObjectMapper().enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
  private static final Map<String, JsonSchema> SCHEMA_CACHE = new ConcurrentHashMap<>();

  @Override
  public Object execute(OutboundConnectorContext context) {
    var request = context.bindVariables(JsonSchemaValidateConnectorRequest.class);
    return validate(request.getSchema(), request.getPayload());
  }

  static Map<String, Object> validate(Object schemaInput, Object payloadInput) {
    JsonSchema schema = loadSchema(schemaInput);
    if (payloadInput == null) {
      throw new ConnectorException(SCHEMA_INVALID, "payload is missing");
    }
    JsonNode payload = toJsonNode(payloadInput, SCHEMA_INVALID, "payload");

    List<String> errors;
    try {
      errors =
          schema.validate(payload).stream()
              .map(ValidationMessage::getMessage)
              .sorted()
              .collect(Collectors.toList());
    } catch (RuntimeException e) {
      throw new ConnectorException(
          INVALID_SCHEMA_DEFINITION, "schema could not be applied: " + e.getMessage(), e);
    }

    if (!errors.isEmpty()) {
      throw new ConnectorException(SCHEMA_INVALID, summarize(errors));
    }
    return Map.of("valid", true);
  }

  private static JsonSchema loadSchema(Object input) {
    if (input == null) {
      throw new ConnectorException(INVALID_SCHEMA_DEFINITION, "schema input is missing");
    }
    JsonNode node = toJsonNode(input, INVALID_SCHEMA_DEFINITION, "schema");
    try {
      return SCHEMA_CACHE.computeIfAbsent(
          node.toString(),
          key -> {
            return JsonSchemaFactory.getInstance(draftOf(node)).getSchema(node);
          });
    } catch (RuntimeException e) {
      throw new ConnectorException(
          INVALID_SCHEMA_DEFINITION, "schema could not be compiled: " + e.getMessage(), e);
    }
  }

  private static SpecVersion.VersionFlag draftOf(JsonNode schema) {
    String declared = schema.path("$schema").asText("");
    if (declared.contains("draft-04")) {
      return SpecVersion.VersionFlag.V4;
    }
    if (declared.contains("draft-06")) {
      return SpecVersion.VersionFlag.V6;
    }
    if (declared.contains("draft-07")) {
      return SpecVersion.VersionFlag.V7;
    }
    if (declared.contains("2019-09")) {
      return SpecVersion.VersionFlag.V201909;
    }
    return SpecVersion.VersionFlag.V202012;
  }

  private static JsonNode toJsonNode(Object input, String errorCode, String name) {
    if (input instanceof JsonNode node) {
      return node;
    }
    if (input instanceof String text) {
      try {
        JsonNode node = MAPPER.readTree(text);
        if (node == null || node.isMissingNode()) {
          throw new ConnectorException(errorCode, name + " is empty");
        }
        return node;
      } catch (JsonProcessingException e) {
        throw new ConnectorException(errorCode, name + " is not valid JSON: " + e.getOriginalMessage(), e);
      }
    }
    return MAPPER.valueToTree(input);
  }

  private static String summarize(List<String> errors) {
    List<String> shown = errors.subList(0, Math.min(errors.size(), MAX_REPORTED_ERRORS));
    String text = String.join("; ", shown);
    int hidden = errors.size() - shown.size();
    return hidden > 0 ? text + "; and " + hidden + " more" : text;
  }
}
