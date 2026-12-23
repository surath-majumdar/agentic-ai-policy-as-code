package governance.cost_center_label_test

import rego.v1

import data.governance.cost_center_label as policy

test_acceptance_label_missing if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
			},
		},
	}
}

test_acceptance_no_labels_at_all if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
		},
	}
}

test_acceptance_free_text_value if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "payments",
			},
		},
	}
}

test_acceptance_another_cost_center if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "CC-2001",
			},
		},
	}
}

test_automatic_missing_metadata_labels_cost_center if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
			},
		},
	}
}

test_automatic_missing_metadata_labels_cost_center_in_another_cost_center if {
	count(policy.deny) > 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
			},
		},
	}
}

test_automatic_other_kinds_are_ignored if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "SomethingElse",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
			},
		},
	}
}

# Rule CCL-1 violation: metadata.labels.cost-center is missing
test_qa_remove_cost_center_label if {
	some msg in policy.deny with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
			},
		},
	}
	startswith(msg, "[CCL-1]")
}

# Rule CCL-2 violation: metadata.labels.cost-center does not match ^CC-[0-9]{4}$
test_qa_set_cost_center_label_to_invalid_format_3_digits if {
	some msg in policy.deny with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "CC-123",
			},
		},
	}
	startswith(msg, "[CCL-2]")
}

# Rule CCL-2 violation: metadata.labels.cost-center does not match ^CC-[0-9]{4}$
test_qa_set_cost_center_label_to_invalid_format_5_digits if {
	some msg in policy.deny with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "CC-12345",
			},
		},
	}
	startswith(msg, "[CCL-2]")
}

# Rule CCL-2 violation: metadata.labels.cost-center does not match ^CC-[0-9]{4}$
test_qa_set_cost_center_label_to_invalid_format_letter if {
	some msg in policy.deny with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "CC-12A4",
			},
		},
	}
	startswith(msg, "[CCL-2]")
}

# Rule CCL-2 violation: metadata.labels.cost-center does not match ^CC-[0-9]{4}$
test_qa_set_cost_center_label_to_invalid_format_missing_cc_prefix if {
	some msg in policy.deny with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "1234",
			},
		},
	}
	startswith(msg, "[CCL-2]")
}

# No rule violation
test_qa_set_cost_center_label_to_valid_format_exactly_4_digits if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "CC-1234",
			},
		},
	}
}

# No rule violation
test_qa_set_cost_center_label_to_valid_format_leading_zeros if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "CC-0000",
			},
		},
	}
}

# No rule violation
test_qa_set_cost_center_label_to_valid_format_maximum_digits if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "CC-9999",
			},
		},
	}
}

# No rule violation
test_qa_set_cost_center_label_to_valid_format_minimum_non_zero if {
	count(policy.deny) == 0 with input as {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {
			"name": "payments-api",
			"namespace": "payments",
			"labels": {
				"app": "payments-api",
				"cost-center": "CC-0001",
			},
		},
	}
}
