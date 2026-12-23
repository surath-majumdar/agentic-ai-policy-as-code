package governance.kafka_topic_partitions

import rego.v1

deny contains msg if {
	input.kind == "KafkaTopic"
	not valid_partition_count
	not exempt
	msg := sprintf("[KTP-1] partitionCount is not exactly 6. Set it to 6 or provide a valid approved ticket.", [])
}

deny contains msg if {
	input.kind == "KafkaTopic"
	not valid_partition_count_required
	msg := sprintf("[KTP-2] partitionCount is missing or not a number. Provide a numeric partitionCount.", [])
}

valid_partition_count if {
	partition_count := to_number(object.get(input, ["spec", "partitionCount"], 0))
	partition_count == 6
}

valid_partition_count if {
	input.metadata.annotations["governance.confluent.io/approved-ticket"] != null
	regex.match("^CHG-[0-9]{5}$", object.get(input, ["metadata", "annotations", "governance.confluent.io/approved-ticket"], ""))
	ticket := object.get(input, ["metadata", "annotations", "governance.confluent.io/approved-ticket"], "")
	ticket != "CHG-00000"
}

valid_partition_count_required if {
	has_partition_count := object.get(input, ["spec", "partitionCount"], null) != null
	has_partition_count
	partition_count := to_number(object.get(input, ["spec", "partitionCount"], 0))
	is_number(partition_count)
}

exempt if {
	ticket := object.get(input, ["metadata", "annotations", "governance.confluent.io/approved-ticket"], "")
	regex.match("^CHG-[0-9]{5}$", ticket)
	ticket != "CHG-00000"
}
