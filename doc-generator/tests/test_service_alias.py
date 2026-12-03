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

Pattern(s):  Gear[1..x], Lever[1..x], Spring[1..x]<br>
Examples:  Gear1, Lever2 (built from `WidgetType`)
"""
    assert expected in widget
    assert widget.index('### URIs') < widget.index('### Service Alias') < widget.index('### Properties')

    # The long description is not part of the output, and Sprocket is deprecated, so it is omitted.
    assert 'followed by the ordinal portion' not in widget
    assert 'Sprocket' not in widget.split('### Property details')[0]

    gizmo = get_section(output, '## Gizmo 1.0.0')
    assert "Pattern(s):  Gizmo[0..x]<br>\nExamples:  Gizmo0 (0-based ordinal)" in gizmo

    plain = get_section(output, '## Plain 1.0.0')
    assert 'Service Alias' not in plain


@patch('urllib.request')
def test_service_alias_html(mockRequest):

    output = generate('html')

    expected = ('<h4>Service Alias:</h4><p><b>Pattern(s):</b>&nbsp; Gear[1..x], Lever[1..x], Spring[1..x]<br>\n'
                '<b>Examples:</b>&nbsp; Gear1, Lever2 (built from <code>WidgetType</code>)</p>')
    assert expected in output
    assert output.index('<h4>URIs:</h4>') < output.index('<h4>Service Alias:</h4>')
    assert output.count('<h4>Service Alias:</h4>') == 2  # Widget and Gizmo, but not Plain
    assert '<b>Pattern(s):</b>&nbsp; Gizmo[0..x]' in output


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
