package governance.cost_center_label

import rego.v1

deny contains msg if {
	input.kind == "Deployment"
	not input.metadata.labels["cost-center"]
	msg := "[CCL-1] cost-center label is missing. Add the cost-center label with a value matching the pattern CC-XXXX where XXXX are exactly four digits."
}

deny contains msg if {
	input.kind == "Deployment"
	cost_center := input.metadata.labels["cost-center"]
	not regex.match("^CC-[0-9]{4}$", cost_center)
	msg := sprintf("[CCL-2] cost-center label value '%v' does not match the pattern CC-XXXX where XXXX are exactly four digits. Update the cost-center label value accordingly.", [cost_center])
}
