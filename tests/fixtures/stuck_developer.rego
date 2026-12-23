package governance.cost_center_label
import rego.v1

deny contains msg if {
    input.kind == "Deployment"
    not object.get(input, ["metadata", "labels", "cost-center"], undefined) != undefined
    msg := "[CCL-1] Cost center label is missing. Add a 'cost-center' label with value matching pattern CC-XXXX where XXXX are exactly four digits."
}

deny contains msg if {
    input.kind == "Deployment"
    cost_center := object.get(input, ["metadata", "labels", "cost-center"], "")
    not re_match("^CC-[0-9]{4}$", cost_center)
    msg := "[CCL-2] Cost center label format is invalid. Value must match pattern CC-XXXX where XXXX are exactly four digits."
}
