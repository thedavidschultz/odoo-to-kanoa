	"""Cancels an existing Kanoa production order from a B2MML
	CancelOperationsSchedule payload.
	
	Expects a work order that already exists in Kanoa. Cancellation is a
	single field change (workOrderStatusId) rather than a full-record
	update.
	"""
	import uuid
	
	logger = system.util.getLogger("CancelOperationsSchedule")
	logger.info("Started")
	
	# Every transaction carries a BODID, including a response to a
	# malformed request, so it is generated before payload parsing.
	bodid = str(uuid.uuid4())
	
	# ── Parse payload ──────────────────────────────────────────────────────
	# Deliberately minimal - a cancellation only needs to identify which
	# work order, not its material, date, or quantity.
	try:
	    payload                  = request["data"]
	    cancelOperationsSchedule = payload["CancelOperationsSchedule"]
	    dataArea                 = cancelOperationsSchedule["DataArea"]
	    operationsSchedule       = dataArea["OperationsSchedule"][0]
	    workOrderName            = operationsSchedule["ID"]
	except Exception as e:
	    error = "Invalid payload structure: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 400, "success": False, "description": error, "BODID": bodid},
	        "statusCode": 400
	    }
	
	logger.info("Processing cancellation for work order: " + workOrderName)
	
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
	
	workOrderId = system.kanoa.utilities.getFieldValue("workOrderId", existing)
	
	# ── Cancel work order ────────────────────────────────────────────────────
	# Assigns the Cancelled status to the order with updateProductionOrderField.
	try:
	    userId = system.kanoa.security.getIDPUserId({"userName": "SYSTEM"})
	
	    woStates = system.kanoa.utilities.convertDatasetToDict(
	        system.kanoa.order.getProductionOrderStates({}), "workOrderStatusName", "workOrderStatusId"
	    )
	    cancelledStatusId = woStates["Cancelled"]
	
	    system.kanoa.order.updateProductionOrderField(
	        workOrderId, "workOrderStatusId", cancelledStatusId, userId
	    )
	
	except Exception as e:
	    error = "Work order cancellation failed: " + str(e)
	    logger.error(error)
	    return {
	        "json":       {"statusCode": 500, "success": False, "description": error, "BODID": bodid, "workOrderName": workOrderName},
	        "statusCode": 500
	    }
	
	description = "Work order %s cancelled successfully" % workOrderName
	logger.info(description)
	return {
	    "json":       {"statusCode": 200, "success": True, "description": description, "BODID": bodid, "workOrderName": workOrderName},
	    "statusCode": 200
	}
