"""cli application"""

from jinja2 import Environment, PackageLoader, select_autoescape


def invoicer():
    env = Environment(
        loader=PackageLoader(__package__, 'templates'),
        autoescape=select_autoescape(['html', 'xml'])

    )
    template = env.get_template('invoice.html')
    print(template.render(name="Foo Bar"))
