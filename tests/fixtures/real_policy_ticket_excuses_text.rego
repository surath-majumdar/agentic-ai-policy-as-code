package governance.kafka_topic_partitions

import rego.v1

deny contains msg if {
	input.kind == "KafkaTopic"
	not valid_partition_count
	msg := "[KTP-1] partitionCount is not exactly 6. Set it to 6 or provide a valid approved-ticket annotation."
}

deny contains msg if {
	input.kind == "KafkaTopic"
	not has_partition_count
	msg := "[KTP-2] partitionCount is missing. Set partitionCount to a number."
}

valid_partition_count if {
	partition_count := object.get(input, ["spec", "partitionCount"], 0)
	partition_count == 6
}

valid_partition_count if {
	partition_count := object.get(input, ["spec", "partitionCount"], 0)
	partition_count != 6
	ticket := object.get(input.metadata.annotations, "governance.confluent.io/approved-ticket", "")
	regex.match("^CHG-[0-9]{5}$", ticket)
	ticket != "CHG-00000"
}

has_partition_count if {
	input.spec.partitionCount
}
