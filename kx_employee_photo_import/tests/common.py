import base64
import csv
import io
import zipfile

from PIL import Image

from odoo import Command

PASSWORD_SUFFIX = '#Photo26'


def picture(fmt='JPEG', size=(64, 48), color=(40, 110, 170), mode='RGB'):
    """A small real picture in ``fmt``."""
    output = io.BytesIO()
    if fmt == 'WEBP':
        from PIL import WebPImagePlugin  # noqa: F401, PLC0415 - Odoo pre-loads only the common formats
    Image.new(mode, size, color).save(output, format=fmt)
    return output.getvalue()


def zip_of(entries, compression=zipfile.ZIP_STORED):
    """``entries``: ``{name: bytes}`` or a list of ``(name, bytes)``."""
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=compression) as archive:
        for name, data in (entries.items() if isinstance(entries, dict) else entries):
            archive.writestr(name, data)
    return output.getvalue()


def csv_of(rows, delimiter=','):
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter)
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue().encode('utf-8')


def xlsx_of(rows):
    import openpyxl  # noqa: PLC0415
    book = openpyxl.Workbook()
    sheet = book.active
    for row in rows:
        sheet.append(row)
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


def b64(data):
    return base64.b64encode(data)


class PhotoImportWorld:
    """People and employees shared by the unit tests and the tours. Mixed into
    TransactionCase or HttpCase; call ``_create_photo_world()`` from
    setUpClass. Every name is fictional. Badge IDs use a ``HLB`` prefix so
    they cannot collide with the random ``041...`` badges of a real database.
    """

    @classmethod
    def _create_photo_world(cls):
        env = cls.env
        cls.company = env.company
        cls.company.name = 'Harbourline Logistics'
        cls.company_nordic = env['res.company'].create({'name': 'Harbourline Nordic'})

        def user(login, name, groups, companies=None):
            companies = companies or cls.company
            new_user = env['res.users'].with_context(no_reset_password=True).create({
                'name': name,
                'login': login,
                'password': login + PASSWORD_SUFFIX,
                'email': '%s@harbourline.example' % login,
                'company_id': companies[0].id,
                'company_ids': [Command.set(companies.ids)],
                'tz': 'Europe/London',
                'group_ids': [Command.set([env.ref(group).id for group in groups])],
            })
            # Some databases create an employee for every new user (an
            # auto-employee add-on). The tests match employees by name, so
            # those extra employees must not exist.
            new_user.with_context(active_test=False).employee_ids.sudo().unlink()
            return new_user

        cls.user_officer = user('photo_officer', 'Ines Duarte', ['base.group_user', 'hr.group_hr_user'])
        cls.user_officer_2 = user('photo_officer2', 'Tomas Berg', ['base.group_user', 'hr.group_hr_user'])
        cls.user_hr_admin = user('photo_hradmin', 'Ruth Okafor', ['base.group_user', 'hr.group_hr_manager'],
                                 cls.company | cls.company_nordic)
        cls.user_sysadmin = user('photo_sysadmin', 'Victor Hale',
                                 ['base.group_user', 'base.group_system', 'hr.group_hr_manager'])
        cls.user_internal = user('photo_internal', 'Nina Sorensen', ['base.group_user'])
        cls.user_portal = env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pat Customer', 'login': 'photo_portal', 'password': 'photo_portal' + PASSWORD_SUFFIX,
            'email': 'photo_portal@customer.example',
            'group_ids': [Command.set([env.ref('base.group_portal').id])],
        })

        Employee = env['hr.employee']

        def employee(name, badge, company=None, **values):
            return Employee.create({
                'name': name,
                'barcode': badge,
                'company_id': (company or cls.company).id,
                'work_email': '%s@harbourline.example' % name.lower().replace(' ', '.'),
                **values,
            })

        cls.emp_ana = employee('Ana Lopez', 'HLB1001', identification_id='HL-ID-0457', job_title='Dispatcher')
        cls.emp_ben = employee('Ben Carter', 'HLB1002', identification_id='HL-ID-0458', job_title='Driver')
        cls.emp_chloe = employee('Chloe Martin', 'HLB1003', job_title='Fleet Planner',
                                 image_1920=b64(picture(color=(200, 60, 60))))
        cls.emp_dev = employee('Dev Patel', 'HLB1004', job_title='Warehouse Operative')
        cls.emp_dev.action_archive()
        cls.emp_sam_a = employee('Sam Rivera', 'HLB1005', job_title='Driver')
        cls.emp_sam_b = Employee.create({'name': 'Sam Rivera', 'barcode': 'HLB1006', 'company_id': cls.company.id,
                                         'work_email': 'sam.rivera2@harbourline.example'})
        cls.emp_lars = employee('Lars Holm', 'HLB2001', company=cls.company_nordic, job_title='Depot Manager')

    # ------------------------------------------------------------------
    # Runs
    # ------------------------------------------------------------------

    def _run(self, user=None, **values):
        Run = self.env['hr.employee.photo.import']
        if user:
            Run = Run.with_user(user)
        return Run.create(values)

    def _zip_run(self, entries, user=None, **values):
        return self._run(user=user, source='zip', zip_file=b64(zip_of(entries)), zip_filename='photos.zip', **values)

    @staticmethod
    def _line(run, source_ref=None, key=None):
        lines = run.line_ids
        if source_ref is not None:
            lines = lines.filtered(lambda line: line.source_ref == source_ref)
        if key is not None:
            lines = lines.filtered(lambda line: line.key_value == key)
        return lines
