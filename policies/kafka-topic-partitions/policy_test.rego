package governance.kafka_topic_partitions_test

import rego.v1

import data.governance.kafka_topic_partitions as policy

test_acceptance_ten_partitions_without_a_ticket if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 10,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_acceptance_ten_partitions_with_an_approved_ticket if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 10,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_acceptance_placeholder_ticket_is_no_approval if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00000",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 10,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_acceptance_a_ticket_does_not_replace_the_partition_count if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_acceptance_standard_topic if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_missing_spec_partitioncount if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_missing_spec_partitioncount_in_ten_partitions_with_an_approved_ticket if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_text_instead_of_a_number_in_spec_partitioncount if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "abc",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_nothing_instead_of_a_number_in_spec_partitioncount if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_null_instead_of_a_number_in_spec_partitioncount if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": null,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_text_instead_of_a_number_in_spec_partitioncount_in_ten_partitions_with_an_approved_ticket if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "abc",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_nothing_instead_of_a_number_in_spec_partitioncount_in_ten_partitions_with_an_approved_ticket if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_null_instead_of_a_number_in_spec_partitioncount_in_ten_partitions_with_an_approved_ticket if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": null,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_ten_partitions_without_a_ticket if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 10,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_placeholder_ticket_is_no_approval if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00000",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 10,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_a_ticket_does_not_replace_the_partition_count if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_missing_spec_partitioncount if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_missing_spec_partitioncount_in_ten_partitions_with_an_approved_ticket if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_text_instead_of_a_number_in_spec_partitioncount if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "abc",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_nothing_instead_of_a_number_in_spec_partitioncount if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_null_instead_of_a_number_in_spec_partitioncount if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": null,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_text_instead_of_a_number_in_spec_partitioncount_in_ten_partitions_with_an_approved_ticket if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "abc",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_nothing_instead_of_a_number_in_spec_partitioncount_in_ten_partitions_with_an_approved_ticket if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored_in_null_instead_of_a_number_in_spec_partitioncount_in_ten_partitions_with_an_approved_ticket if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-00015",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": null,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

# Rule KTP-1 violation: partition count is not exactly 6. Exception does not apply because annotation is missing.
test_qa_partition_count_below_limit if {
	some msg in policy.deny with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 5,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
	startswith(msg, "[KTP-1]")
}

# Rule KTP-1 violation: partition count is not exactly 6. Exception does not apply because annotation is missing.
test_qa_partition_count_above_limit if {
	some msg in policy.deny with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 7,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
	startswith(msg, "[KTP-1]")
}

# Rule KTP-1 does not apply: partition count is exactly 6.
test_qa_partition_count_at_limit if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

# Rule KTP-1 violation: partition count is not exactly 6. Exception applies because annotation matches pattern and is not CHG-00000.
test_qa_partition_count_with_valid_exception if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-12345",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

# Rule KTP-1 violation: partition count is not exactly 6. Exception does not apply because annotation is missing.
test_qa_partition_count_zero if {
	some msg in policy.deny with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 0,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
	startswith(msg, "[KTP-1]")
}

# Rule KTP-1 violation: partition count is not exactly 6. Exception does not apply because annotation is missing.
test_qa_partition_count_negative if {
	some msg in policy.deny with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": -1,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
	startswith(msg, "[KTP-1]")
}

# Rule KTP-1 does not apply: partition count is exactly 6.
test_qa_partition_count_as_string_valid if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "6",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
}

# Rule KTP-2 violation: partition count is missing or not a number. Exception does not apply because there is no annotation.
test_qa_partition_count_as_non_numeric_string if {
	some msg in policy.deny with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"partitionCount": "not-a-number",
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
	startswith(msg, "[KTP-2]")
}

# Rule KTP-2 violation: partition count is missing or not a number. Exception does not apply because there is no annotation.
test_qa_missing_partition_count if {
	some msg in policy.deny with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 3,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
	startswith(msg, "[KTP-2]")
}

test_qa_planted_bug_partitioncount_10_governance_confluent_io_approved_ticket_chg_0001 if {
	some msg in policy.deny with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
			"annotations": {
				"governance.confluent.io/approved-ticket": "CHG-0001",
			},
		},
		"spec": {
			"replicas": 3,
			"partitionCount": 10,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
		},
	}
	startswith(msg, "[KTP-1]")
}
