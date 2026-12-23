package governance.kafka_topic_partitions

import rego.v1

deny contains msg if {
	input.kind == "KafkaTopic"
	partition_count := object.get(input, ["spec", "partitionCount"], 0)
	partition_count != 6
	not approved
	msg := sprintf("[KTP-1] partitionCount is %v. Set it to exactly 6 or provide a valid approved ticket.", [partition_count])
}

approved if {
	ticket := object.get(input, ["metadata", "annotations", "governance.confluent.io/approved-ticket"], "")
	regex.match("^CHG-[0-9]{5}$", ticket)
	ticket != "CHG-00000"
}
