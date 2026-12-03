#! /usr/local/bin/python3
# Copyright Notice:
# Copyright 2017-2020 Distributed Management Task Force, Inc. All rights reserved.
# License: BSD 3-Clause License. For full text see link: https://github.com/DMTF/Redfish-Tools/blob/main/LICENSE.md

"""
File: util.py

Brief: Utility method(s) needed by multiple doc generator classes.


Initial author: Second Rise LLC.
"""

import urllib.request
import json
import os
import re
import warnings

class DocGenUtilities:
    """ Redfish Documentation Generator Utilities. """

    timeout = 4 # Seconds for HTTP timeout

    @staticmethod
    def load_as_json(filename):
        """Load json data from a file, printing an error message on failure."""

        # We will generate an "unversioned" odata URI, which is not a thing that exists,
        # in order to group objects. This is a hack and should be eliminated.
        if '/odata.json' in filename:
            return None

        data = {}
        try:
            # Parse file as json
            jsondata = open(filename, 'r', encoding="utf8")
            data = json.load(jsondata)
            jsondata.close()
        except (OSError, json.JSONDecodeError) as ex:
            warnings.warn('Unable to read %(filename)s: %(message)s' % {'filename': filename, 'message': str(ex)})

        return data


    @staticmethod
    def http_load_as_json(uri):
        """Load a URI and convert from JSON"""

        try:
            if '://' not in uri:
                uri = 'http://' + uri

            # We will generate an "unversioned" odata URI, which is not a thing that exists,
            # in order to group objects. This is a hack and should be eliminated.
            if 'odata.json' in uri:
                return None

            f = urllib.request.urlopen(uri, None, DocGenUtilities.timeout)
            json_string = f.read().decode('utf-8')
            json_data = json.loads(json_string)
            return json_data

        except Exception as ex:
            warnings.warn("Unable to retrieve data from '%(uri)s': %(message)s" % {'uri': uri, 'message': str(ex)})
            return None


    @staticmethod
    def http_load(uri):
        """ Load URI and return response """
        try:
            if '://' not in uri:
                uri = 'http://' + uri

            f = urllib.request.urlopen(uri, None, DocGenUtilities.timeout)
            return f.read().decode('utf-8')

        except Exception as ex:
            warnings.warn("Unable to retrieve data from '%(uri)s': %(message)s" % {'uri': uri, 'message': str(ex)})
            return None


    @staticmethod
    def html_get_links(uri):
        """ Get the links from an HTML page at a URI """
        content = DocGenUtilities.http_load(uri)
        links = []

        if content:
            urlinfo = urllib.parse.urlparse(uri)
            urlpath = ''.join([urlinfo.scheme, '://', urlinfo.netloc])

            m = re.findall('href="([^"]+)"', content)
            for href in m:
                if re.match(r'\S+://', href):
                    links.append(href)
                elif href.startswith('/'):
                    links.append(''.join([urlpath, href]))
                else:
                    if uri.endswith('/'):
                        links.append(''.join([uri, href]))
                    else:
                        links.append('/'.join([uri, href]))

        return links


    @staticmethod
    def local_get_links(path):
        """ Get the file names with full paths at path """
        path = os.path.abspath(path)
        filenames = os.listdir(path)

        filenames = [os.path.join(path, x) for x in filenames]
        return filenames

    @staticmethod
    def compare_versions(version, context_version):
        """ Returns +1 if version is newer than context_version, -1 if version is older, 0 if equal """

        if version == context_version:
            return 0
        else:
            if '_' in version:
                sep = '_'
            else:
                sep = '.'
            version_parts = version.split(sep)
            if '_' in context_version:
                sep = '_'
            else:
                sep = '.'
            context_parts = context_version.split(sep)

            # versions are expected to have three parts, but fill in 0 if not
            while len(version_parts) < 3:
                version_parts.append("0")
            while len(context_parts) < 3:
                context_parts.append("0")
            for i in range(3):
                if int(version_parts[i]) > int(context_parts[i]):
                    return 1
                if int(version_parts[i]) < int(context_parts[i]):
                    return -1
            return 0


    @staticmethod
    def make_unversioned_ref(this_ref):
        """Get the un-versioned string based on a (possibly versioned) ref"""
        unversioned = None
        pattern = re.compile(r'(.+)\.v([^\.]+)\.json(#.+)?')
        match = pattern.fullmatch(this_ref)
        if not match and 'odata' in this_ref:
            pattern = re.compile(r'(.+/odata)\.(.+)\.json(#.+)?')
            match = pattern.fullmatch(this_ref)
        if match:
            unversioned = match.group(1) + '.json'
            if match.group(3):
                unversioned += match.group(3)

        return unversioned


    @staticmethod
    def get_ref_version(this_ref):
        """Get the version string based on a (possibly versioned) ref"""

        version_string = None
        pattern = re.compile(r'.+\.v([^\.]+)\.json.*')
        match = pattern.fullmatch(this_ref)
        if match:
            version_string = match.group(1)
            version_string = version_string.replace('_', '.')
        return version_string


    @staticmethod
    def get_payload_name(schema_name, version, action_name=None, action_type=None):

        major_version = version.split('.')[0]
        payload_name = schema_name + '-v' + major_version + '-'
        if action_name:
            if action_type:
                payload_name += action_name + '-' + action_type + '.json'
            else:
                payload_name += 'action-' + action_name + '.json'
        else:
            payload_name += 'example.json'

        return payload_name


    # Regular expressions used to turn a ServiceAliasPattern into displayable patterns.
    _alias_named_group = re.compile(r'\(\?<([A-Za-z_][A-Za-z0-9_]*)>(?:[^()\\]|\\.)*\)')
    _alias_one_based = re.compile(r'\[1-9\]\[0-9\]\*')
    _alias_zero_based = re.compile(r'\\d\+|\[0-9\]\+')
    _alias_leftover_regex = re.compile(r'[\\()\[\]*+?|{}^$]')

    @staticmethod
    def _service_alias_enum_ref_name(prop_info):
        """Get the local definition name that a property (or the items of an array property) refers to, or None."""
        refs = []
        if '$ref' in prop_info:
            refs.append(prop_info['$ref'])
        for elt in prop_info.get('anyOf', []):
            if '$ref' in elt:
                refs.append(elt['$ref'])
        if '$ref' in prop_info.get('items', {}):
            refs.append(prop_info['items']['$ref'])
        for ref in refs:
            if ref.startswith('#/definitions/'):
                return ref[len('#/definitions/'):]
        return None

    @staticmethod
    def _service_alias_group_source(group_name, schema_name, definitions, include_deprecated=False):
        """Find the enumeration that a named capture group of a service alias pattern refers to.

        The group name is the name of an enumeration type; it can also be the name of a property whose type is an
        enumeration, or, failing that, the property marked with the category annotation.

        Returns None if the enumeration cannot be found. Otherwise, returns a tuple of the enumeration members
        (a list of (name, is_deprecated) tuples; deprecated members are omitted unless include_deprecated is true), and a dict describing where the values come from, either
        {'kind': 'property', 'name': <property name>} or {'kind': 'enumeration', 'name': <enumeration name>}.
        The category-tagged property that uses the enumeration is preferred as the source, then any other property that
        uses it, and finally the enumeration itself.
        """
        def members_of(definition):
            if not definition or 'enum' not in definition:
                return None
            deprecated = definition.get('enumDeprecated', {})
            return [(x, x in deprecated) for x in definition['enum'] if include_deprecated or x not in deprecated]

        properties = {k: v for k, v in definitions.get(schema_name, {}).get('properties', {}).items() if isinstance(v, dict)}

        # The category annotation has an empty value on the property that defines the categories (links to resource
        # collections of a single category have the category as the value).
        category_properties = [k for k, v in properties.items() if v.get('category') == '']

        enum_name = None
        if members_of(definitions.get(group_name)) is not None:
            enum_name = group_name
        else:
            candidates = [group_name] if group_name in properties else category_properties
            for prop_name in candidates:
                ref_name = DocGenUtilities._service_alias_enum_ref_name(properties[prop_name])
                if ref_name and members_of(definitions.get(ref_name)) is not None:
                    enum_name = ref_name
                    break
        if enum_name is None:
            return None

        using_properties = [k for k, v in properties.items() if DocGenUtilities._service_alias_enum_ref_name(v) == enum_name]
        tagged = [x for x in using_properties if x in category_properties]
        if tagged:
            source = {'kind': 'property', 'name': tagged[0]}
        elif group_name in using_properties:
            source = {'kind': 'property', 'name': group_name}
        elif using_properties:
            source = {'kind': 'property', 'name': using_properties[0]}
        else:
            source = {'kind': 'enumeration', 'name': enum_name}
        return members_of(definitions[enum_name]), source

    @staticmethod
    def expand_service_alias_pattern(pattern, schema_name, definitions, include_deprecated=False):
        """Convert a ServiceAliasPattern regular expression to a list of displayable patterns.

        See describe_service_alias_pattern, which also returns the sources of the values used in the patterns.
        """
        return DocGenUtilities.describe_service_alias_pattern(pattern, schema_name, definitions, include_deprecated)['patterns']

    @staticmethod
    def describe_service_alias_pattern(pattern, schema_name, definitions, include_deprecated=False):
        """Convert a ServiceAliasPattern regular expression to displayable patterns, and find the sources of their values.

        Named capture groups, such as (?<Category>[A-Za-z]+), are replaced by each member of the enumeration they
        reference, producing one pattern per member (or per combination, if there are several groups). The ordinal
        portion is shown as [1..x] for a 1-based ordinal ([1-9][0-9]*) or [0..x] for a 0-based one (\\d+).

        If the pattern uses regular expression syntax that is not understood, or a named capture group cannot be
        resolved, the original pattern is returned (as the only pattern, with no sources) and a warning is issued.

        schema_name: name of the schema, such as "PowerDistribution"
        definitions: the definitions of the (latest version of the) schema
        include_deprecated: if true, patterns that use deprecated enumeration members are included (and flagged);
                            otherwise they are omitted.

        Returns a dict:
            patterns: list of the displayable patterns
            deprecated: list of booleans, parallel to patterns; true if the pattern uses a deprecated enumeration member
            sources: list of dicts, one per named capture group in the pattern, describing where the values come from:
                     {'kind': 'property', 'name': ...} for a property that uses the enumeration, or
                     {'kind': 'enumeration', 'name': ...} when there is no such property. Empty if the pattern has no
                     named capture groups.
        """
        text = pattern
        if text.startswith('^'):
            text = text[1:]
        if text.endswith('$') and not text.endswith('\\$'):
            text = text[:-1]

        text = DocGenUtilities._alias_one_based.sub('[1..x]', text)
        text = DocGenUtilities._alias_zero_based.sub('[0..x]', text)

        # Splitting on the group regex gives: literal, group name, literal, group name, ..., literal
        pieces = DocGenUtilities._alias_named_group.split(text)
        literals = pieces[0::2]
        group_names = pieces[1::2]

        member_lists = []
        sources = []
        for group_name in group_names:
            group_source = DocGenUtilities._service_alias_group_source(group_name, schema_name, definitions, include_deprecated)
            if not group_source or not group_source[0]:
                warnings.warn('Unable to resolve named group "%(group)s" of the service alias pattern "%(pattern)s" for %(schema)s.'
                              % {'group': group_name, 'pattern': pattern, 'schema': schema_name})
                return {'patterns': [pattern], 'deprecated': [False], 'sources': []}
            member_lists.append(group_source[0])
            if group_source[1] not in sources:
                sources.append(group_source[1])

        # Make sure we understand everything that is left after the groups and ordinals are replaced.
        for literal in literals:
            leftover = literal.replace('[1..x]', '').replace('[0..x]', '')
            if DocGenUtilities._alias_leftover_regex.search(leftover):
                warnings.warn('Unable to convert the service alias pattern "%(pattern)s" for %(schema)s.'
                              % {'pattern': pattern, 'schema': schema_name})
                return {'patterns': [pattern], 'deprecated': [False], 'sources': []}

        results = [('', False)]
        for i, literal in enumerate(literals):
            results = [(x + literal, dep) for x, dep in results]
            if i < len(member_lists):
                results = [(x + member, dep or member_dep) for x, dep in results for member, member_dep in member_lists[i]]
        return {'patterns': [x for x, dep in results], 'deprecated': [dep for x, dep in results], 'sources': sources}
