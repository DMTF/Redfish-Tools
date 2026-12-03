# Copyright Notice:
# Copyright 2026 Distributed Management Task Force, Inc. All rights reserved.
# License: BSD 3-Clause License. For full text see link: https://github.com/DMTF/Redfish-Tools/blob/main/LICENSE.md

"""
File: test_service_alias.py

Brief: Tests for the output of the service alias annotations.
"""

import os
import copy
from unittest.mock import patch
import pytest
from doc_generator import DocGenerator
from doc_gen_util import DocGenUtilities

testcase_path = os.path.join('tests', 'samples', 'service_alias')

base_config = {
    'excluded_by_match': ['@odata.count', '@odata.navigationLink'],
    'profile_resources': {},
    'units_translation': {},
    'excluded_annotations_by_match': ['@odata.count', '@odata.navigationLink'],
    'excluded_schemas': [],
    'excluded_properties': ['@odata.id', '@odata.context', '@odata.type'],
    'excluded_pattern_props': [r'^([a-zA-Z_][a-zA-Z0-9_]*)?@(odata|Redfish|Message)\.[a-zA-Z_][a-zA-Z0-9_.]+$'],
    'schema_link_replacements': {},
    'profile': {},
    'escape_chars': [],
}


def generate(output_format, **config_overrides):
    config = copy.deepcopy(base_config)
    config['output_format'] = output_format
    config.update(config_overrides)

    input_dir = os.path.abspath(testcase_path)
    config['uri_to_local'] = {'redfish.dmtf.org/schemas/v1': input_dir}
    config['local_to_uri'] = {input_dir: 'redfish.dmtf.org/schemas/v1'}

    docGen = DocGenerator([input_dir], '/dev/null', config)
    return docGen.generate_docs()


def get_section(output, heading_text):
    """ Return the part of the output from the heading for a schema to the heading for the next schema. """
    start = output.index(heading_text)
    next_heading = output.find('\n## ', start + 1)
    return output[start:] if next_heading == -1 else output[start:next_heading]


@patch('urllib.request')
def test_service_alias_markdown(mockRequest):
    """ The Service Alias section follows the URIs and precedes the properties. """

    output = generate('markdown')

    widget = get_section(output, '## Widget 1.0.0')
    expected = """### Service Alias

Service aliases for this resource are constructed using the `WidgetType` property value as defined in schema.

Pattern(s):  `Gear[1..x]`, `Lever[1..x]`, `Spring[1..x]`<br>
Example(s):  Gear1, Lever2 (built from `WidgetType`)
"""
    assert expected in widget
    assert widget.index('### URIs') < widget.index('### Service Alias') < widget.index('### Properties')

    # The long description is not part of the output, and Sprocket is deprecated, so it is omitted.
    assert 'followed by the ordinal portion' not in widget
    assert 'Sprocket' not in widget.split('### Property details')[0]

    gizmo = get_section(output, '## Gizmo 1.0.0')
    # No named capture group, so there is no lead-in statement.
    assert "### Service Alias\n\nPattern(s):  `Gizmo[0..x]`<br>\nExample(s):  Gizmo0 (0-based ordinal)" in gizmo
    assert 'constructed using' not in gizmo

    plain = get_section(output, '## Plain 1.0.0')
    assert 'Service Alias' not in plain


@patch('urllib.request')
def test_service_alias_html(mockRequest):

    output = generate('html')

    expected = ('<h4>Service Alias:</h4>'
                '<p>Service aliases for this resource are constructed using the <code>WidgetType</code> property value as defined in schema.</p>'
                '<p><b>Pattern(s):</b>&nbsp; <code>Gear[1..x]</code>, <code>Lever[1..x]</code>, <code>Spring[1..x]</code><br>\n'
                '<b>Example(s):</b>&nbsp; Gear1, Lever2 (built from <code>WidgetType</code>)</p>')
    assert expected in output
    assert output.index('<h4>URIs:</h4>') < output.index('<h4>Service Alias:</h4>')
    assert output.count('<h4>Service Alias:</h4>') == 2  # Widget and Gizmo, but not Plain
    assert '<h4>Service Alias:</h4><p><b>Pattern(s):</b>&nbsp; <code>Gizmo[0..x]</code>' in output


@pytest.mark.filterwarnings('ignore:Schema URI Mapping')
def test_include_service_alias_config_default_true():
    config = DocGenerator.combine_configs()
    assert config['include_service_alias'] is True


@pytest.mark.filterwarnings('ignore:Schema URI Mapping')
def test_include_service_alias_config_file_option():
    assert DocGenerator.combine_configs(config_data={'include_service_alias': False})['include_service_alias'] is False
    assert DocGenerator.combine_configs(config_data={'include_service_alias': True})['include_service_alias'] is True


@patch('urllib.request')
def test_service_alias_excluded_by_config(mockRequest):
    """ With include_service_alias set to false, there is no Service Alias output, but the rest is unchanged. """

    for output_format, marker in [('markdown', 'Service Alias'), ('html', 'Service Alias:')]:
        assert marker in generate(output_format)
        output = generate(output_format, include_service_alias=False)
        assert marker not in output
        assert 'Pattern(s)' not in output
        assert 'WidgetType' in output  # the schema is still documented


def test_expand_fixed_pattern():
    assert DocGenUtilities.expand_service_alias_pattern('^Chassis[1-9][0-9]*$', 'Chassis', {}) == ['Chassis[1..x]']


def test_expand_zero_based_pattern():
    assert DocGenUtilities.expand_service_alias_pattern('^Drive\\d+$', 'Drive', {}) == ['Drive[0..x]']
    assert DocGenUtilities.expand_service_alias_pattern('^Drive[0-9]+$', 'Drive', {}) == ['Drive[0..x]']


def test_expand_group_from_enum_definition():
    definitions = {'ControlType': {'enum': ['Temperature', 'Power']}}
    result = DocGenUtilities.expand_service_alias_pattern(
        '^(?<ControlType>[A-Za-z]+)Control[1-9][0-9]*$', 'Control', definitions)
    assert result == ['TemperatureControl[1..x]', 'PowerControl[1..x]']


def test_expand_group_from_property_name():
    """ The group is named for a property, and the property refers to the enumeration. """
    definitions = {
        'Thing': {'properties': {'EquipmentType': {'$ref': '#/definitions/PowerEquipmentType'}}},
        'PowerEquipmentType': {'enum': ['RackPDU', 'FloorPDU', 'UPS', 'TransferSwitch']},
    }
    result = DocGenUtilities.expand_service_alias_pattern(
        '^(?<EquipmentType>[A-Za-z]+)[1-9][0-9]*$', 'Thing', definitions)
    assert result == ['RackPDU[1..x]', 'FloorPDU[1..x]', 'UPS[1..x]', 'TransferSwitch[1..x]']


def test_expand_group_from_category_property():
    """ The group is not the name of an enumeration or a property, so the property with the category annotation is used. """
    definitions = {
        'Thing': {'properties': {
            'Name': {'type': 'string'},
            'EquipmentType': {'anyOf': [{'$ref': '#/definitions/PowerEquipmentType'}, {'type': 'null'}], 'category': ''},
            'Branches': {'$ref': 'http://redfish.dmtf.org/schemas/v1/CircuitCollection.json#/definitions/CircuitCollection', 'category': 'Branch'},
        }},
        'PowerEquipmentType': {'enum': ['RackPDU', 'UPS']},
    }
    result = DocGenUtilities.expand_service_alias_pattern(
        '^(?<Kind>[A-Za-z]+)[1-9][0-9]*$', 'Thing', definitions)
    assert result == ['RackPDU[1..x]', 'UPS[1..x]']


def test_expand_omits_deprecated_members():
    definitions = {'Kind': {'enum': ['A', 'B'], 'enumDeprecated': {'B': 'Deprecated.'}}}
    result = DocGenUtilities.expand_service_alias_pattern('^(?<Kind>[A-Za-z]+)[1-9][0-9]*$', 'Thing', definitions)
    assert result == ['A[1..x]']


def test_expand_unresolved_group_falls_back_to_pattern_and_warns():
    pattern = '^(?<Missing>[A-Za-z]+)[1-9][0-9]*$'
    with pytest.warns(UserWarning, match='Unable to resolve'):
        result = DocGenUtilities.expand_service_alias_pattern(pattern, 'Thing', {})
    assert result == [pattern]


def test_expand_unrecognized_syntax_falls_back_to_pattern_and_warns():
    pattern = '^(Fan|Pump)[1-9][0-9]*$'
    with pytest.warns(UserWarning, match='Unable to convert'):
        result = DocGenUtilities.expand_service_alias_pattern(pattern, 'Thing', {})
    assert result == [pattern]


def describe(pattern, schema_name, definitions):
    return DocGenUtilities.describe_service_alias_pattern(pattern, schema_name, definitions)


def test_sources_none_without_named_group():
    assert describe('^Chassis[1-9][0-9]*$', 'Chassis', {})['sources'] == []


def test_source_is_category_property_that_uses_the_enumeration():
    definitions = {
        'Thing': {'properties': {
            'EquipmentType': {'$ref': '#/definitions/PowerEquipmentType', 'category': ''},
            'OtherType': {'$ref': '#/definitions/PowerEquipmentType'},
        }},
        'PowerEquipmentType': {'enum': ['RackPDU', 'UPS']},
    }
    # The group name is the enumeration type; the property that has the category annotation is the source.
    result = describe('^(?<PowerEquipmentType>[A-Za-z]+)[1-9][0-9]*$', 'Thing', definitions)
    assert result['patterns'] == ['RackPDU[1..x]', 'UPS[1..x]']
    assert result['sources'] == [{'kind': 'property', 'name': 'EquipmentType'}]


def test_source_is_property_named_for_the_group():
    definitions = {
        'Thing': {'properties': {'ReadingType': {'anyOf': [{'$ref': '#/definitions/ReadingType'}, {'type': 'null'}]}}},
        'ReadingType': {'enum': ['Temperature', 'Power']},
    }
    result = describe('^(?<ReadingType>[A-Za-z]+)[1-9][0-9]*$', 'Thing', definitions)
    assert result['sources'] == [{'kind': 'property', 'name': 'ReadingType'}]


def test_source_is_enumeration_when_no_property_uses_it():
    definitions = {
        'Thing': {'properties': {'Name': {'type': 'string'}}},
        'Category': {'enum': ['Primary', 'Secondary'], 'category': ''},
    }
    result = describe('^(?<Category>[A-Za-z]+)Connector[1-9][0-9]*$', 'Thing', definitions)
    assert result['patterns'] == ['PrimaryConnector[1..x]', 'SecondaryConnector[1..x]']
    assert result['sources'] == [{'kind': 'enumeration', 'name': 'Category'}]


def test_sources_empty_when_pattern_cannot_be_resolved():
    with pytest.warns(UserWarning):
        assert describe('^(?<Missing>[A-Za-z]+)[1-9][0-9]*$', 'Thing', {})['sources'] == []


@patch('urllib.request')
def test_service_alias_lead_in_for_enumeration_markdown(mockRequest, tmp_path):
    """ When no property uses the enumeration the lead-in refers to the enumeration value. """
    import json, shutil
    input_dir = str(tmp_path)
    for name in ['Widget.json', 'Widget.v1_0_0.json']:
        shutil.copy(os.path.join(testcase_path, name), input_dir)
    versioned = os.path.join(input_dir, 'Widget.v1_0_0.json')
    data = json.load(open(versioned))
    data['definitions']['Widget']['properties'].pop('WidgetType')
    json.dump(data, open(versioned, 'w'))

    config = copy.deepcopy(base_config)
    config['output_format'] = 'markdown'
    config['uri_to_local'] = {'redfish.dmtf.org/schemas/v1': input_dir}
    config['local_to_uri'] = {input_dir: 'redfish.dmtf.org/schemas/v1'}
    output = DocGenerator([input_dir], '/dev/null', config).generate_docs()

    assert ('### Service Alias\n\nService aliases for this resource are constructed using a `WidgetType` '
            'enumeration value as defined in schema.\n\nPattern(s):  `Gear[1..x]`') in output


def test_describe_flags_deprecated_members_when_included():
    definitions = {'Kind': {'enum': ['A', 'B'], 'enumDeprecated': {'B': 'Deprecated.'}}}
    pattern = '^(?<Kind>[A-Za-z]+)[1-9][0-9]*$'
    omitted = DocGenUtilities.describe_service_alias_pattern(pattern, 'Thing', definitions)
    assert omitted['patterns'] == ['A[1..x]']
    assert omitted['deprecated'] == [False]
    included = DocGenUtilities.describe_service_alias_pattern(pattern, 'Thing', definitions, include_deprecated=True)
    assert included['patterns'] == ['A[1..x]', 'B[1..x]']
    assert included['deprecated'] == [False, True]


@patch('urllib.request')
def test_service_alias_deprecated_values_normative_markdown(mockRequest):
    """ Normative documents include deprecated values, flagged as deprecated. """
    widget = get_section(generate('markdown', normative=True), '## Widget 1.0.0')
    assert "Pattern(s):  `Gear[1..x]`, `Lever[1..x]`, `Spring[1..x]`, `Sprocket[1..x]` (deprecated)<br>" in widget


@patch('urllib.request')
def test_service_alias_deprecated_values_normative_html(mockRequest):
    output = generate('html', normative=True)
    assert '<code>Spring[1..x]</code>, <code>Sprocket[1..x]</code> (deprecated)<br>' in output


@patch('urllib.request')
def test_service_alias_deprecated_values_omitted_when_not_normative(mockRequest):
    for output_format in ['markdown', 'html']:
        output = generate(output_format)
        assert 'Sprocket[1..x]' not in output
        assert 'Pattern(s)' in output
