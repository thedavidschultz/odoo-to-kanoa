package io.amarach.connector.jsonata;

import com.dashjoin.jsonata.Jsonata;

import io.camunda.connector.api.annotation.OutboundConnector;
import io.camunda.connector.api.error.ConnectorException;
import io.camunda.connector.api.outbound.OutboundConnectorContext;
import io.camunda.connector.api.outbound.OutboundConnectorFunction;

/**
 * Evaluates a JSONata expression against an input payload.
 *
 * The expression is supplied per element instance, so the connector has
 * no knowledge of any particular payload shape. It returns the result
 * of the evaluation, or fails with JSONATA_PARSE_ERROR (the expression
 * is not valid JSONata) or JSONATA_EVAL_ERROR (the expression failed
 * against this payload).
 */
@OutboundConnector(
    name = "JSONATA-TRANSFORM",
    inputVariables = {"expression", "payload"},
    type = "io.amarach:jsonata-transform:1"
)
public class JsonataConnectorFunction implements OutboundConnectorFunction {

  @Override
  public Object execute(OutboundConnectorContext context) throws Exception {
    var request = context.bindVariables(JsonataConnectorRequest.class);

    Jsonata expression;
    try {
      expression = Jsonata.jsonata(request.getExpression());
    } catch (Exception e) {
      throw new ConnectorException(
          "JSONATA_PARSE_ERROR",
          "Failed to parse JSONata expression: " + e.getMessage(),
          e);
    }

    try {
      return expression.evaluate(request.getPayload());
    } catch (Exception e) {
      throw new ConnectorException(
          "JSONATA_EVAL_ERROR",
          "Failed to evaluate JSONata expression against payload: " + e.getMessage(),
          e);
    }
  }
}
