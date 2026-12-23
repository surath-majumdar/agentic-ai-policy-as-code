package governance.kafka_topic_durability

import rego.v1

deny contains msg if {
	input.kind == "KafkaTopic"
	not input.spec.replicas
	msg := "[KTD-1] replicas field is required."
}

deny contains msg if {
	input.kind == "KafkaTopic"
	input.spec.replicas < 3
	msg := sprintf("[KTD-1] replicas is %v. Set it to 3 or more.", [input.spec.replicas])
}

deny contains msg if {
	input.kind == "KafkaTopic"
	not input.spec.configs["min.insync.replicas"]
	msg := "[KTD-2] min.insync.replicas field is required."
}

deny contains msg if {
	input.kind == "KafkaTopic"
	min_insync_replicas := to_number(input.spec.configs["min.insync.replicas"])
	min_insync_replicas < 2
	msg := sprintf("[KTD-2] min.insync.replicas is %v. Set it to at least 2.", [min_insync_replicas])
}

deny contains msg if {
	input.kind == "KafkaTopic"
	min_insync_replicas := to_number(input.spec.configs["min.insync.replicas"])
	replicas := input.spec.replicas
	min_insync_replicas >= replicas
	msg := sprintf("[KTD-2] min.insync.replicas is %v. Set it to less than replicas (%v).", [min_insync_replicas, replicas])
}
