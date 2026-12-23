package governance.kafka_topic_durability

import rego.v1

deny contains msg if {
	input.kind == "KafkaTopic"
	not valid_replica_count
	msg := "[KTD-1] replicas is less than 3. Set it to 3 or more."
}

valid_replica_count if {
	replicas := to_number(object.get(input, ["spec", "replicas"], "0"))
	replicas >= 3
}

deny contains msg if {
	input.kind == "KafkaTopic"
	not valid_insync_replicas
	msg := "[KTD-2] min.insync.replicas is less than 2 or greater than or equal to replicas. Set it to be between 2 and replicas - 1."
}

valid_insync_replicas if {
	replicas := to_number(object.get(input, ["spec", "replicas"], "0"))
	min_insync_replicas_str := object.get(input, ["spec", "configs", "min.insync.replicas"], "")
	min_insync_replicas := to_number(min_insync_replicas_str)
	min_insync_replicas >= 2
	min_insync_replicas < replicas
}
