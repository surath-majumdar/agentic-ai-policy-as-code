package governance.kafka_topic_durability_test

import rego.v1

import data.governance.kafka_topic_durability as policy

test_acceptance_two_replicas if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 2,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
			"configs": {
				"min.insync.replicas": "2",
			},
		},
	}
}

test_acceptance_one_in_sync_replica if {
	count(policy.deny) > 0 with input as {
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
			"configs": {
				"min.insync.replicas": "1",
			},
		},
	}
}

test_acceptance_all_replicas_must_be_in_sync if {
	count(policy.deny) > 0 with input as {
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
			"configs": {
				"min.insync.replicas": "3",
			},
		},
	}
}

test_acceptance_configs_missing if {
	count(policy.deny) > 0 with input as {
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

test_acceptance_five_replicas_with_three_in_sync if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 5,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
			"configs": {
				"min.insync.replicas": "3",
			},
		},
	}
}

test_automatic_missing_spec_replicas if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
			"configs": {
				"min.insync.replicas": "2",
			},
		},
	}
}

test_automatic_missing_spec_replicas_in_five_replicas_with_three_in_sync if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
			"configs": {
				"min.insync.replicas": "3",
			},
		},
	}
}

test_automatic_missing_spec_configs_min_insync_replicas if {
	count(policy.deny) > 0 with input as {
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
			"configs": {},
		},
	}
}

test_automatic_missing_spec_configs_min_insync_replicas_in_five_replicas_with_three_in_sync if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 5,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
			"configs": {},
		},
	}
}

test_automatic_other_kinds_are_ignored if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 2,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
			"configs": {
				"min.insync.replicas": "2",
			},
		},
	}
}

# No rule is violated; all conditions are satisfied.
test_qa_valid_configuration_at_minimum_values if {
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
			"configs": {
				"min.insync.replicas": "2",
			},
		},
	}
}

# No rule is violated; all conditions are satisfied.
test_qa_valid_configuration_with_higher_values if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 4,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
			"configs": {
				"min.insync.replicas": "3",
			},
		},
	}
}

# Rule KTD-2 is violated because spec.configs.min.insync.replicas is higher than or equal to spec.replicas.
test_qa_min_insync_replicas_equals_replica_count if {
	some msg in policy.deny with input as {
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
			"configs": {
				"min.insync.replicas": "3",
			},
		},
	}
	startswith(msg, "[KTD-2]")
}

# Rule KTD-2 is violated because spec.configs.min.insync.replicas is higher than or equal to spec.replicas.
test_qa_min_insync_replicas_above_replica_count if {
	some msg in policy.deny with input as {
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
			"configs": {
				"min.insync.replicas": "4",
			},
		},
	}
	startswith(msg, "[KTD-2]")
}

# Rule KTD-1 is violated because spec.replicas is lower than 3.
test_qa_replica_count_just_below_minimum if {
	some msg in policy.deny with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 2,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
			"configs": {
				"min.insync.replicas": "2",
			},
		},
	}
	startswith(msg, "[KTD-1]")
}

# No rule is violated; all conditions are satisfied.
test_qa_replica_count_just_above_minimum if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "platform.confluent.io/v1beta1",
		"kind": "KafkaTopic",
		"metadata": {
			"name": "orders",
			"namespace": "confluent",
		},
		"spec": {
			"replicas": 4,
			"partitionCount": 6,
			"kafkaClusterRef": {
				"name": "kafka-golden",
			},
			"configs": {
				"min.insync.replicas": "2",
			},
		},
	}
}

# Rule KTD-2 is violated because spec.configs.min.insync.replicas is lower than 2.
test_qa_min_insync_replicas_just_below_minimum if {
	some msg in policy.deny with input as {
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
			"configs": {
				"min.insync.replicas": "1",
			},
		},
	}
	startswith(msg, "[KTD-2]")
}

# No rule is violated; all conditions are satisfied.
test_qa_min_insync_replicas_just_at_minimum if {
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
			"configs": {
				"min.insync.replicas": "2",
			},
		},
	}
}
