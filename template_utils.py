import jinja2
import typing

from jinja2 import meta
from pathlib import Path
from protobuf import wkt


class TemplateBuilder:
    _templates: dict[str, jinja2.Template]

    def __init__(self, template_dir: Path | str, caching: bool = True):
        # Setup Jinja environment
        self._env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(template_dir),
            autoescape=jinja2.select_autoescape(['html', 'xml', 'j2'])
        )
        # Add custom functions
        self._env.globals['format_date'] = self._format_date
        self._env.globals['format_time'] = self._format_time
        self._env.globals['format_short_date'] = self._format_short_date

        self._templates = {}
        self._caching = caching

    def build(self, template_name: str, data: dict[str, typing.Any]) -> str:
        template = self._get_template(template_name)
        return template.render(**data)

    def get_template_variables(self, template_name: str) -> list[str]:
        assert(self._env.loader)
        source, _, _ = self._env.loader.get_source(self._env, template_name)
        content = self._env.parse(source)
        return list(meta.find_undeclared_variables(content))

    def _get_template(self, template_name: str):
        if template_name not in self._templates or not self._caching:
            self._templates[template_name] = self._env.get_template(template_name)
        return self._templates[template_name]

    def _format_date(self, date: wkt.Timestamp) -> str:
        # Format as short local month style, e.g. 'Jan 6th, 2026'
        dt = date.to_datetime()
        day = dt.day
        # Determine ordinal suffix
        if 10 <= day % 100 <= 20:
            suffix = 'th'
        else:
            suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(day % 10, 'th')
        return f"{dt.strftime('%b')} {day}{suffix}, {dt.year}"
    
    def _format_short_date(self, date: wkt.Timestamp) -> str:
        dt = date.to_datetime()
        return dt.strftime('%m/%d/%Y')


    def _format_time(self, t: float) -> str:
        return f"{t:.1f} hrs"

