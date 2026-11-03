	"""Updates an existing Kanoa production order from a B2MML
	ChangeOperationsSchedule payload.
	
	Expects a work order that already exists in Kanoa - this endpoint does
	not create orders. Material master data is managed outside this
	integration; the referenced material must already exist in Kanoa, or
	the request is rejected.
	"""
	import uuid
	
	logger = system.util.getLogger("ChangeOperationsSchedule")
	logger.info("Started")
	
	# Hardcoded to match this integration's ERP default. Not read from the
	# payload's MaterialRequirement.Quantity[0].UnitOfMeasure field.
	UOM_NAME = "units"
	
	# Every transaction carries a BODID, including a response to a
	# malformed request, so it is generated before payload parsing.
	bodid = str(uuid.uuid4())
	
	# ── Parse payload ──────────────────────────────────────────────────────
	try:
	    payload                  = request["data"]
	    changeOperationsSchedule = payload["ChangeOperationsSchedule"]
	    dataArea                 = changeOperationsSchedule["DataArea"]
	    operationsSchedule       = dataArea["OperationsSchedule"][0]
	    workOrderName            = operationsSchedule["ID"]
	    operationsRequest        = operationsSchedule["OperationsRequest"][0]
	    endTime                  = operationsRequest["EndTime"]
	    segmentRequirement       = operationsRequest["SegmentRequirement"][0]
	    materialRequirement      = segmentRequirement["MaterialRequirement"][0]
	    materialDefinition       = materialRequirement["MaterialDefinitionID"][0]
	    quantityString           = materialRequirement["Quantity"][0]["QuantityString"]
	except Exception as e:
	    error = "Invalid payload structure: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 400, "success": False, "description": error, "BODID": bodid},
	        "statusCode": 400
	    }
	
	logger.info("Processing change for work order: " + workOrderName)
	
	# ── Confirm work order exists ───────────────────────────────────────────
	try:
	    existing = system.kanoa.order.getProductionOrders({"workOrderName": workOrderName})
	except Exception as e:
	    error = "Work order lookup failed: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 500, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 500
	    }
	
	if existing.getRowCount() == 0:
	    error = "Work order %s does not exist in Kanoa" % workOrderName
	    logger.warn(error)
	    return {
	        "json":       {"statusCode": 404, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 404
	    }
	
	# The full current record is used as the base for the update below, so
	# fields this endpoint does not change (workOrderStatusId, modeId,
	# workOrderSourceId, etc.) are preserved rather than overwritten.
	# updateProductionOrder takes a complete woInfo dict, not a partial
	# patch.
	currentOrder = system.kanoa.utilities.convertDatasetRowToJSON(existing, 0)
	workOrderId  = currentOrder["workOrderId"]
	
	# ── Confirm material exists ──────────────────────────────────────────────
	# Material master data is managed outside this integration; a missing
	# material is a data-integrity error, not something this script
	# resolves by creating one.
	try:
	    itemId = system.kanoa.utilities.getFieldValue(
	        "itemId", system.kanoa.item.getItems({"itemName": materialDefinition})
	    )
	except Exception as e:
	    error = "Material lookup failed: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 500, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 500
	    }
	
	if itemId is None:
	    error = "Material %s does not exist in Kanoa" % materialDefinition
	    logger.warn(error)
	    return {
	        "json":       {"statusCode": 400, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 400
	    }
	
	# ── Confirm unit of measure exists ───────────────────────────────────────
	# Units of measure are managed and versioned by Odoo; a missing unit
	# is a data-integrity error, not something this script resolves by
	# creating one.
	try:
	    itemUnitId = system.kanoa.utilities.getFieldValue(
	        "itemUnitId", system.kanoa.item.getItemUnits({"itemUnitName": UOM_NAME})
	    )
	except Exception as e:
	    error = "Unit of measure lookup failed: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 500, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 500
	    }
	
	if itemUnitId is None:
	    error = "Unit of measure %s does not exist in Kanoa" % UOM_NAME
	    logger.warn(error)
	    return {
	        "json":       {"statusCode": 400, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 400
	    }
	
	# ── Validate due date ──────────────────────────────────────────────────
	if endTime != "":
	    try:
	        dueDate = system.date.parse(endTime, "yyyy-MM-dd'T'HH:mm:ss'Z'")
	    except Exception as e:
	        error = "Invalid due date format: " + str(e)
	        logger.warn(error)
	        return {
	            "json":       {"statusCode": 400, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	            "statusCode": 400
	        }
	else:
	    error = "Due date cannot be empty"
	    logger.warn(error)
	    return {
	        "json":       {"statusCode": 400, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 400
	    }
	
	# ── Validate quantity ──────────────────────────────────────────────────
	if quantityString != "" and quantityString != "0":
	    try:
	        quantity = float(quantityString)
	    except Exception as e:
	        error = "Invalid quantity value: " + str(e)
	        logger.warn(error)
	        return {
	            "json":       {"statusCode": 400, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	            "statusCode": 400
	        }
	else:
	    error = "Quantity cannot be 0 or empty"
	    logger.warn(error)
	    return {
	        "json":       {"statusCode": 400, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 400
	    }
	
	# ── Update work order ────────────────────────────────────────────────────
	try:
	    userId = system.kanoa.security.getIDPUserId({"userName": "SYSTEM"})
	
	    woInfo                  = currentOrder
	    woInfo["itemId"]        = itemId
	    woInfo["itemUnitId"]    = itemUnitId
	    woInfo["reqdQty"]       = quantity
	    woInfo["dueDate"]       = dueDate
	    woInfo["updateClients"] = True
	
	    system.kanoa.order.updateProductionOrder(woInfo, userId)
	
	except Exception as e:
	    error = "Work order update failed: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 500, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 500
	    }
	
	description = "Work order %s changed successfully" % workOrderName
	logger.info(description)
	return {
	    "json":       {"statusCode": 200, "success": True, "description": description, "BODID": bodid, "workOrderName": workOrderName},
	    "statusCode": 200
	}