	"""Creates a Kanoa production order from a B2MML ProcessOperationsSchedule
	payload.
	
	Expects a work order that does not yet exist in Kanoa - this endpoint
	is for order creation only. Material master data is managed outside
	this integration; the referenced material must already exist in Kanoa,
	or the request is rejected.
	"""
	import uuid
	
	logger = system.util.getLogger("ProcessOperationsSchedule")
	logger.info("Started")
	
	# Hardcoded to match this integration's ERP default. Not read from the
	# payload's MaterialRequirement.Quantity[0].UnitOfMeasure field.
	UOM_NAME = "units"
	
	# Represents "ERP" as this integration's order source, per Kanoa's
	# configured workOrderSource table.
	WORK_ORDER_SOURCE_ID = 1
	
	# Every transaction carries a BODID, including a response to a
	# malformed request, so it is generated before payload parsing.
	bodid = str(uuid.uuid4())
	
	# ── Parse payload ──────────────────────────────────────────────────────
	try:
	    payload                   = request["data"]
	    processOperationsSchedule = payload["ProcessOperationsSchedule"]
	    dataArea                  = processOperationsSchedule["DataArea"]
	    operationsSchedule        = dataArea["OperationsSchedule"][0]
	    workOrderName             = operationsSchedule["ID"]
	    operationsRequest         = operationsSchedule["OperationsRequest"][0]
	    endTime                   = operationsRequest["EndTime"]
	    segmentRequirement        = operationsRequest["SegmentRequirement"][0]
	    materialRequirement       = segmentRequirement["MaterialRequirement"][0]
	    materialDefinition        = materialRequirement["MaterialDefinitionID"][0]
	    quantityString            = materialRequirement["Quantity"][0]["QuantityString"]
	except Exception as e:
	    error = "Invalid payload structure: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 400, "success": False, "description": error, "BODID": bodid},
	        "statusCode": 400
	    }
	
	logger.info("Processing work order: " + workOrderName)
	
	# ── Confirm work order does not already exist ───────────────────────────
	try:
	    existing = system.kanoa.order.getProductionOrders({"workOrderName": workOrderName})
	except Exception as e:
	    error = "Work order lookup failed: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 500, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 500
	    }
	
	if existing.getRowCount() > 0:
	    error = "Work order %s already exists in Kanoa" % workOrderName
	    logger.warn(error)
	    return {
	        "json":       {"statusCode": 409, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 409
	    }
	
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
	
	# ── Create work order ────────────────────────────────────────────────────
	try:
	    userId = system.kanoa.security.getIDPUserId({"userName": "SYSTEM"})
	
	    modeId = system.kanoa.utilities.getFieldValue(
	        "modeId", system.kanoa.asset.getModes({"modeName": "Production"})
	    )
	
	    woStates = system.kanoa.utilities.convertDatasetToDict(
	        system.kanoa.order.getProductionOrderStates({}), "workOrderStatusName", "workOrderStatusId"
	    )
	    workOrderStatusId = woStates["Released"]
	
	    woInfo = {
	        "assetId":           None,
	        "dueDate":           dueDate,
	        "itemId":            itemId,
	        "itemUnitId":        itemUnitId,
	        "modeId":            modeId,
	        "note":              None,
	        "reqdQty":           quantity,
	        "updateClients":     True,
	        "workOrderName":     workOrderName,
	        "workOrderSourceId": WORK_ORDER_SOURCE_ID,
	        "workOrderStatusId": workOrderStatusId,
	        "workOrderTitle":    None,
	    }
	
	    workOrderId = system.kanoa.order.addProductionOrder(woInfo, userId)
	
	except Exception as e:
	    error = "Work order creation failed: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 500, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 500
	    }
	
	description = "Work order %s created successfully" % workOrderName
	logger.info(description)
	return {
	    "json":       {"statusCode": 200, "success": True, "description": description, "BODID": bodid, "workOrderName": workOrderName},
	    "statusCode": 200
	}