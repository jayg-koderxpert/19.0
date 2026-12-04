import base64
import hashlib
import logging

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import escape_psql

from ..utils import photo_folder, spreadsheet
from ..utils.photo_archive import MAX_ENTRIES, ArchiveRefused, PhotoArchive
from ..utils.photo_checks import PhotoRejected, check_photo, is_markup_image
from ..utils.web_fetch import fetch_photo

_logger = logging.getLogger(__name__)

PARAM_PREFIX = 'hr_employee_photo_import.'
PARAM_ALLOW_WEB = PARAM_PREFIX + 'allow_web_addresses'
PARAM_ALLOWED_HOSTS = PARAM_PREFIX + 'allowed_hosts'
PARAM_MAX_PHOTO_MB = PARAM_PREFIX + 'max_photo_mb'
PARAM_MAX_WEB = PARAM_PREFIX + 'max_web_addresses'

DEFAULT_MAX_PHOTO_MB = 5
MAX_PHOTO_MB_RANGE = (1, 20)
DEFAULT_MAX_WEB = 100
MAX_WEB_RANGE = (1, 500)
MAX_LINES = MAX_ENTRIES

UPLOAD_SOURCES = ('zip', 'sheet_zip')
SHEET_SOURCES = ('sheet_zip', 'sheet_url', 'sheet_folder')
# Fields describing what the run reads; frozen once it was checked.
OPTION_FIELDS = {
    'source', 'match_key', 'only_missing', 'include_archived',
    'zip_file', 'zip_filename', 'sheet_file', 'sheet_filename', 'company_id',
}
LINE_CREATE_BATCH = 50


class HrEmployeePhotoImport(models.Model):
    _name = 'hr.employee.photo.import'
    _description = 'Employee Photo Import'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char(string='Reference', required=True, readonly=True, copy=False,
                       default=lambda self: self.env._('New'))
    state = fields.Selection(
        [('draft', 'Draft'), ('checked', 'Checked'), ('applied', 'Applied'), ('restored', 'Restored')],
        string='Status', default='draft', required=True, readonly=True, copy=False, tracking=True)
    source = fields.Selection(
        [('zip', 'ZIP of photos'),
         ('sheet_zip', 'Spreadsheet + ZIP'),
         ('sheet_url', 'Spreadsheet with web addresses'),
         ('sheet_folder', 'Spreadsheet with server folder file names')],
        string='Photo Source', default='zip', required=True, tracking=True,
        help="Where the photos come from. Web addresses and the server folder are "
             "available to HR administrators only, once enabled.")
    allowed_sources = fields.Json(compute='_compute_allowed_sources')
    match_key = fields.Selection(
        [('barcode', 'Badge ID'),
         ('identification_id', 'Identification No'),
         ('work_email', 'Work Email'),
         ('name', 'Employee Name')],
        string='Match Employees By', default='barcode', required=True, tracking=True,
        help="The employee detail the file names (ZIP) or column 1 (spreadsheet) contain.")
    only_missing = fields.Boolean(
        string='Only Employees Without a Photo', default=True,
        help="Leave employees who already have a real photo alone. "
             "Odoo's generated initials picture counts as no photo.")
    include_archived = fields.Boolean(
        string='Include Archived Employees',
        help="Also match employees who are archived.")
    zip_file = fields.Binary(string='Photos (ZIP)', attachment=True, copy=False)
    zip_filename = fields.Char(string='ZIP File Name', copy=False)
    sheet_file = fields.Binary(string='Spreadsheet', attachment=True, copy=False,
                               help=".xlsx, .xls or .csv. Row 1 is a header; column 1 the employee "
                                    "key, column 2 the photo.")
    sheet_filename = fields.Char(string='Spreadsheet File Name', copy=False)
    template_file = fields.Binary(string='Template', compute='_compute_template_file')

    line_ids = fields.One2many('hr.employee.photo.import.line', 'import_id', string='Lines', copy=False)
    problem_line_ids = fields.One2many(
        'hr.employee.photo.import.line', 'import_id', string='Problem Lines',
        domain=[('status', 'in', ('no_match', 'several', 'duplicate', 'invalid'))])
    line_count = fields.Integer(string='Photos', compute='_compute_counts', store=True)
    ready_count = fields.Integer(string='Ready', compute='_compute_counts', store=True)
    problem_count = fields.Integer(string='Problems', compute='_compute_counts', store=True)
    skipped_count = fields.Integer(string='Skipped', compute='_compute_counts', store=True,
                                   help="Employees who already have a photo.")
    applied_count = fields.Integer(string='Applied', compute='_compute_counts', store=True)
    restored_count = fields.Integer(string='Restored', compute='_compute_counts', store=True)

    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True,
                                 default=lambda self: self.env.company)
    user_id = fields.Many2one('res.users', string='Created By', required=True, readonly=True,
                              default=lambda self: self.env.user, index=True)
    checked_by_id = fields.Many2one('res.users', string='Checked By', readonly=True, copy=False)
    checked_on = fields.Datetime(string='Checked On', readonly=True, copy=False)
    applied_by_id = fields.Many2one('res.users', string='Applied By', readonly=True, copy=False)
    applied_on = fields.Datetime(string='Applied On', readonly=True, copy=False)
    restored_by_id = fields.Many2one('res.users', string='Restored By', readonly=True, copy=False)
    restored_on = fields.Datetime(string='Restored On', readonly=True, copy=False)

    # ------------------------------------------------------------------
    # Limits and permissions
    # ------------------------------------------------------------------

    @api.model
    def _get_policy(self):
        """The import settings. ``sudo``: HR officers and HR administrators
        may not read system parameters; only these four named keys are read,
        nothing is written."""
        params = self.env['ir.config_parameter'].sudo()

        def bounded(key, default, low_high):
            try:
                value = int(params.get_param(key) or default)
            except (TypeError, ValueError):
                value = default
            return min(max(value, low_high[0]), low_high[1])

        hosts = params.get_param(PARAM_ALLOWED_HOSTS) or ''
        return {
            'allow_web': params.get_param(PARAM_ALLOW_WEB) in ('True', 'true', '1'),
            'allowed_hosts': [host for host in hosts.replace(';', ',').replace('\n', ',').split(',') if host.strip()],
            'max_photo_mb': bounded(PARAM_MAX_PHOTO_MB, DEFAULT_MAX_PHOTO_MB, MAX_PHOTO_MB_RANGE),
            'max_web': bounded(PARAM_MAX_WEB, DEFAULT_MAX_WEB, MAX_WEB_RANGE),
        }

    @api.model
    def _permitted_sources(self):
        """Photo sources the current user may use right now."""
        user = self.env.user
        if not user.has_group('hr.group_hr_user'):
            return []
        sources = list(UPLOAD_SOURCES)
        if user.has_group('hr.group_hr_manager'):
            if self._get_policy()['allow_web']:
                sources.append('sheet_url')
            if photo_folder.configured_folder():
                sources.append('sheet_folder')
        return sources

    def _check_source_permitted(self, source=None):
        """Refuse, server-side, a source the current user may not use. Runs
        on create/write of the source and again on Check and Apply."""
        if self.env.su:
            return
        wanted_sources = {source} if source else set(self.mapped('source'))
        permitted = self._permitted_sources()
        for wanted in wanted_sources:
            if wanted not in permitted:
                label = dict(self._fields['source']._description_selection(self.env)).get(wanted, wanted)
                raise AccessError(self.env._(
                    "You may not use the photo source “%(name)s”. Upload a ZIP instead, or ask an "
                    "HR administrator; web addresses and the server folder must also be enabled "
                    "by a system administrator or the server operator.", name=label))

    @api.depends_context('uid')
    def _compute_allowed_sources(self):
        allowed = self._permitted_sources()
        for run in self:
            run.allowed_sources = allowed

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------

    @api.depends('line_ids.status')
    def _compute_counts(self):
        problems = {'no_match', 'several', 'duplicate', 'invalid'}
        for run in self:
            statuses = run.line_ids.mapped('status')
            run.line_count = len(statuses)
            run.ready_count = statuses.count('ready')
            run.problem_count = sum(1 for status in statuses if status in problems)
            run.skipped_count = statuses.count('has_photo')
            run.applied_count = statuses.count('applied')
            run.restored_count = statuses.count('restored')

    def _template_headings(self):
        self.ensure_one()
        _ = self.env._
        keys = {
            'barcode': (_('Badge ID'), '041000123'),
            'identification_id': (_('Identification No'), 'ID-2026-0457'),
            'work_email': (_('Work Email'), 'ana.lopez@example.com'),
            'name': (_('Employee Name'), 'Ana Lopez'),
        }
        photos = {
            'sheet_zip': (_('Photo file in the ZIP'), '041000123.jpg'),
            'sheet_url': (_('Photo web address (https)'), 'https://photos.example.com/staff/041000123.jpg'),
            'sheet_folder': (_('Photo file in the server folder'), 'badge-day-2026/041000123.jpg'),
        }
        key_heading, key_example = keys[self.match_key]
        photo_heading, photo_example = photos.get(self.source, photos['sheet_zip'])
        return key_heading, photo_heading, key_example, photo_example

    @api.depends('source', 'match_key')
    def _compute_template_file(self):
        for run in self:
            key_heading, photo_heading, key_example, photo_example = run._template_headings()
            content = spreadsheet.build_template(
                key_heading, photo_heading, key_example, photo_example, self.env._('Employee photos'))
            run.template_file = base64.b64encode(content)

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not self.env.su:
                vals['user_id'] = self.env.uid
            if vals.get('source'):
                self._check_source_permitted(vals['source'])
            if vals.get('name', self.env._('New')) == self.env._('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.employee.photo.import') or self.env._('New')
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if 'user_id' in vals:
                raise UserError(self.env._("The creator of a photo import cannot be changed."))
            if OPTION_FIELDS & set(vals) and any(run.state != 'draft' for run in self):
                raise UserError(self.env._(
                    "This photo import was already checked. Reset it to draft to change its options or files."))
            if vals.get('source'):
                self._check_source_permitted(vals['source'])
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_open_runs(self):
        if self.env.su or self.env.user.has_group('hr.group_hr_manager'):
            return
        if any(run.state in ('applied', 'restored') for run in self):
            raise UserError(self.env._(
                "Only HR administrators can delete an applied or restored photo import: deleting it "
                "removes the record of what was changed and the possibility to undo it."))

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    def _rejection_message(self, rejection, policy):
        _ = self.env._
        code = rejection.code
        messages = {
            'empty': _("The file is empty."),
            'too_large': _("The photo is larger than %(limit)s MB.", limit=policy['max_photo_mb']),
            'not_image': _("Not a supported image. Use JPEG, PNG or WebP."),
            'type_refused': _("%(kind)s pictures are not accepted. Use JPEG, PNG or WebP.",
                              kind=rejection.params.get('kind', '')),
            'too_many_pixels': _("The photo has more than 25 megapixels. Make it smaller and check again."),
            'address_not_allowed': _("Address not allowed. Only https addresses of public hosts "
                                     "(and of the allowed hosts, if a list is set) are used."),
            'download_failed': _("The photo could not be downloaded."),
            'too_many_redirects': _("The photo could not be downloaded: the address redirects too many times."),
            'folder_not_found': _("File not found in the photo folder."),
            'encrypted': _("This file is password-protected inside the ZIP."),
            'nested_archive': _("Archives inside the ZIP are not opened. Put the photos in the ZIP itself."),
            'suspicious_compression': _("This file is compressed in an unusual way and was not read."),
            'unreadable_entry': _("This file could not be read from the ZIP."),
            'missing_in_zip': _("No file with this name in the ZIP."),
            'ambiguous_in_zip': _("Several files in the ZIP have this name. Write the folder too, "
                                  "e.g. team-a/photo.jpg."),
            'empty_photo_ref': _("Column 2 (the photo) is empty."),
        }
        return messages.get(code) or _("The photo could not be used.")

    def _archive_refusal(self, refusal):
        _ = self.env._
        return {
            'bad_zip': _("The uploaded file is not a valid ZIP archive."),
            'too_many_entries': _("The ZIP holds more than %(limit)s files. Split it into several imports.",
                                  limit=MAX_ENTRIES),
            'too_big': _("The ZIP would unpack to more than 500 MB. Split it into several imports."),
        }[refusal.code]

    def _sheet_refusal(self, refusal):
        _ = self.env._
        return {
            'empty': _("The spreadsheet is empty."),
            'unsupported': _("The spreadsheet must be an .xlsx, .xls or .csv file."),
            'unreadable': _("The spreadsheet could not be read. Save it again as .xlsx or .csv and retry."),
            'too_many_rows': _("The spreadsheet has more than %(limit)s rows. Split it into several imports.",
                               limit=MAX_LINES),
        }[refusal.code]

    # ------------------------------------------------------------------
    # Check
    # ------------------------------------------------------------------

    def action_check(self):
        for run in self:
            if run.state not in ('draft', 'checked'):
                raise UserError(self.env._("Only a draft or checked photo import can be checked."))
            run._check_source_permitted()
            policy = run._get_policy()
            candidates = run._read_candidates(policy)
            run.line_ids.unlink()
            run._create_lines(candidates)
            run._match_lines()
            run.write({
                'state': 'checked',
                'checked_by_id': self.env.uid,
                'checked_on': fields.Datetime.now(),
            })
            run.message_post(body=self.env._(
                "Checked: %(ready)s ready, %(problems)s with a problem, %(skipped)s already with a photo.",
                ready=run.ready_count, problems=run.problem_count, skipped=run.skipped_count))
        return True

    def _require_file(self, field_name, label):
        if not self[field_name]:
            raise UserError(self.env._("Upload the %(file)s first.", file=label))
        return base64.b64decode(self[field_name])

    def _open_archive(self):
        data = self._require_file('zip_file', self.env._('ZIP of photos'))
        try:
            return PhotoArchive(data)
        except ArchiveRefused as refusal:
            raise UserError(self._archive_refusal(refusal))

    def _read_sheet(self):
        data = self._require_file('sheet_file', self.env._('spreadsheet'))
        try:
            rows = spreadsheet.read_rows(data, self.sheet_filename)
        except spreadsheet.SheetRefused as refusal:
            raise UserError(self._sheet_refusal(refusal))
        if not rows:
            raise UserError(self.env._("The spreadsheet has no rows below the header."))
        return rows

    def _read_candidates(self, policy):
        """Yield one dict per photo with either ``photo`` bytes or a
        ``rejection``. Nothing is written to employees here."""
        self.ensure_one()
        max_bytes = policy['max_photo_mb'] * 1024 * 1024

        def checked(read):
            try:
                return {'photo': check_photo(read(), max_bytes)}
            except PhotoRejected as rejection:
                if rejection.log_detail:
                    _logger.info("Employee photo import %s: photo refused (%s): %s",
                                 self.name, rejection.code, rejection.log_detail)
                return {'rejection': rejection}

        if self.source == 'zip':
            archive = self._open_archive()
            for info in archive.entries:
                yield {
                    'source_ref': '/'.join(part for part in info.filename.replace('\\', '/').split('/') if part),
                    'key_value': archive.key_of(info),
                    **checked(lambda info=info: archive.read(info, max_bytes)),
                }
            return

        rows = self._read_sheet()
        if self.source == 'sheet_zip':
            archive = self._open_archive()

            def read(reference):
                return archive.read(archive.find(reference), max_bytes)
        elif self.source == 'sheet_url':
            addresses = {photo for _row, _key, photo in rows if photo}
            if len(addresses) > policy['max_web']:
                raise UserError(self.env._(
                    "The spreadsheet lists %(count)s web addresses; one import may fetch at most %(limit)s. "
                    "Split it into several imports.", count=len(addresses), limit=policy['max_web']))
            fetched = {}

            def read(address):
                if address not in fetched:
                    try:
                        fetched[address] = fetch_photo(address, max_bytes, policy['allowed_hosts'])
                    except PhotoRejected as rejection:
                        fetched[address] = rejection
                if isinstance(fetched[address], PhotoRejected):
                    raise fetched[address]
                return fetched[address]
        else:
            folder = photo_folder.configured_folder()
            if not photo_folder.folder_is_available(folder):
                raise UserError(self.env._(
                    "The photo folder set in the server configuration is not available. "
                    "Ask your server operator."))

            def read(name):
                return photo_folder.read_from_folder(folder, name, max_bytes)

        for number, key, reference in rows:
            if reference:
                outcome = checked(lambda reference=reference: read(reference))
            else:
                outcome = {'rejection': PhotoRejected('empty_photo_ref')}
            yield {
                'row_number': number,
                'key_value': key,
                'source_ref': reference,
                **outcome,
            }

    def _create_lines(self, candidates):
        """Store the candidates in small batches, so a large ZIP never sits in
        memory as a whole."""
        self.ensure_one()
        policy = self._get_policy()
        Line = self.env['hr.employee.photo.import.line']
        batch = []
        for sequence, candidate in enumerate(candidates, start=1):
            if sequence > MAX_LINES:
                raise UserError(self.env._("One photo import handles at most %(limit)s photos. "
                                           "Split the file into several imports.", limit=MAX_LINES))
            values = {
                'import_id': self.id,
                'sequence': sequence,
                'row_number': candidate.get('row_number') or 0,
                'key_value': candidate.get('key_value') or '',
                'source_ref': candidate.get('source_ref') or '',
            }
            if 'photo' in candidate:
                encoded = base64.b64encode(candidate['photo'])
                values.update(status='ready', photo=encoded, preview=encoded)
            else:
                values.update(status='invalid', message=self._rejection_message(candidate['rejection'], policy))
            batch.append(values)
            if len(batch) >= LINE_CREATE_BATCH:
                Line.create(batch)
                batch = []
        if batch:
            Line.create(batch)
        if not self.line_ids:
            raise UserError(self.env._("No photo was found in the uploaded file."))

    def _employee_domain(self, key):
        if self.match_key in ('barcode', 'identification_id'):
            return [(self.match_key, '=', key)]
        return [(self.match_key, '=ilike', escape_psql(key))]

    def _match_lines(self):
        """Match every candidate line to exactly one employee, as the current
        user, so employee rules and allowed companies apply."""
        self.ensure_one()
        _ = self.env._
        Employee = self.env['hr.employee'].with_context(active_test=not self.include_archived)
        found = {}
        lines = self.line_ids.filtered(lambda line: line.status == 'ready')
        for line in lines:
            key = (line.key_value or '').strip()
            if not key:
                line.write({'status': 'no_match', 'message': _("No employee key.")})
                continue
            if key not in found:
                found[key] = Employee.search(self._employee_domain(key), limit=2)
            employees = found[key]
            if not employees:
                message = _("No employee has this %(key)s.", key=self._match_key_label())
                if not self.include_archived and Employee.with_context(active_test=False).search_count(
                        self._employee_domain(key) + [('active', '=', False)], limit=1):
                    message = _("Only an archived employee has this %(key)s. Tick “Include Archived "
                                "Employees” to use it.", key=self._match_key_label())
                line.write({'status': 'no_match', 'message': message})
            elif len(employees) > 1:
                message = _("Several employees have this %(key)s.", key=self._match_key_label())
                if self.match_key == 'name':
                    message = _("Several employees have this name. Match by Badge ID or Work Email instead.")
                line.write({'status': 'several', 'message': message})
            else:
                line.employee_id = employees

        matched = lines.filtered(lambda line: line.status == 'ready')
        per_employee = {}
        for line in matched:
            per_employee.setdefault(line.employee_id.id, self.env['hr.employee.photo.import.line'])
            per_employee[line.employee_id.id] |= line
        for group in per_employee.values():
            if len(group) > 1:
                group.write({
                    'status': 'duplicate',
                    'message': _("%(count)s photos in this import are for the same employee; none of them is used.",
                                 count=len(group)),
                })
        for line in matched.filtered(lambda line: line.status == 'ready'):
            if self.only_missing and self._employee_has_photo(line.employee_id):
                line.write({'status': 'has_photo', 'message': _("Already has a photo; left as it is.")})
            else:
                line.message = False

    def _match_key_label(self):
        return dict(self._fields['match_key']._description_selection(self.env))[self.match_key].lower()

    @api.model
    def _employee_has_photo(self, employee):
        """A real photo: anything stored that is not Odoo's generated SVG
        avatar (or any other SVG/XML)."""
        value = employee.with_context(bin_size=False).image_1920
        if not value:
            return False
        prefix = value[:8192] if isinstance(value, (str, bytes)) else b''
        try:
            head = base64.b64decode(prefix)
        except ValueError:
            return True
        return not is_markup_image(head)

    @staticmethod
    def _checksum(value):
        if not value:
            return False
        if isinstance(value, str):
            value = value.encode()
        return hashlib.sha256(value).hexdigest()

    # ------------------------------------------------------------------
    # Apply / Restore / Reset
    # ------------------------------------------------------------------

    def action_apply(self):
        self.ensure_one()
        self = self.with_context(bin_size=False)  # noqa: PLW0642 - photos are read as data, never as sizes
        _ = self.env._
        if self.state != 'checked':
            raise UserError(_("Check the photo import before applying it."))
        self._check_source_permitted()
        lines = self.line_ids.filtered(lambda line: line.status == 'ready')
        if not lines:
            raise UserError(_("No line is ready to apply."))
        updated = self.env['hr.employee']
        for line in lines:
            employee = line.employee_id.with_context(active_test=False, bin_size=False)
            if not employee.exists() or not employee.has_access('write'):
                line.write({'status': 'invalid',
                            'message': _("You can no longer change this employee.")})
                continue
            if self.only_missing and self._employee_has_photo(employee):
                line.write({'status': 'has_photo',
                            'message': _("Got a photo after the check; left as it is.")})
                continue
            had_photo = self._employee_has_photo(employee)
            previous = employee.image_1920 if had_photo else False
            try:
                with self.env.cr.savepoint():
                    employee.image_1920 = line.photo
                    employee.flush_recordset(['image_1920'])
                # read back what Odoo stored (it resizes), for the Restore check
                employee.invalidate_recordset(['image_1920'])
            except (UserError, AccessError) as error:
                _logger.info("Employee photo import %s: writing the photo of employee %s failed: %s",
                             self.name, employee.id, error)
                line.write({'status': 'invalid', 'message': _("The photo could not be written to this employee.")})
                continue
            line.write({
                'status': 'applied',
                'message': False,
                'had_previous_photo': had_photo,
                'previous_photo': previous,
                'applied_checksum': self._checksum(employee.image_1920),
                'photo': False,
            })
            employee._message_log(body=Markup("<p>%s</p>") % _(
                "Photo replaced by the photo import %(reference)s.", reference=self.name))
            updated |= employee
        self.write({'state': 'applied', 'applied_by_id': self.env.uid, 'applied_on': fields.Datetime.now()})
        self.message_post(body=_("Applied: %(count)s photos written to employees.", count=len(updated)))
        if not updated:
            return True
        return {
            'type': 'ir.actions.act_window',
            'name': _("Employees updated by %(reference)s", reference=self.name),
            'res_model': 'hr.employee',
            'view_mode': 'kanban,list,form',
            'views': [(False, 'kanban'), (False, 'list'), (False, 'form')],
            'domain': [('id', 'in', updated.ids)],
            'context': {'active_test': False, 'create': False},
        }

    def action_restore(self):
        self.ensure_one()
        self = self.with_context(bin_size=False)  # noqa: PLW0642 - photos are read as data, never as sizes
        _ = self.env._
        if self.state != 'applied':
            raise UserError(_("Only an applied photo import can be restored."))
        left_alone = []
        for line in self.line_ids.filtered(lambda line: line.status == 'applied'):
            employee = line.employee_id.with_context(active_test=False, bin_size=False)
            if not employee.exists() or not employee.has_access('write'):
                line.message = _("You can no longer change this employee; left as it is.")
                left_alone.append(line.source_ref or line.key_value)
                continue
            if self._checksum(employee.image_1920) != line.applied_checksum:
                line.message = _("The photo was changed after this import; left as it is.")
                left_alone.append(employee.name)
                continue
            employee.image_1920 = line.previous_photo if line.had_previous_photo else False
            employee.flush_recordset(['image_1920'])
            line.write({'status': 'restored', 'message': False})
            employee._message_log(body=Markup("<p>%s</p>") % _(
                "Previous photo put back: the photo import %(reference)s was undone.", reference=self.name))
        self.write({'state': 'restored', 'restored_by_id': self.env.uid, 'restored_on': fields.Datetime.now()})
        body = Markup("<p>%s</p>") % _("Restored: %(count)s previous photos put back.", count=self.restored_count)
        if left_alone:
            body += Markup("<p>%s</p><ul>%s</ul>") % (
                _("Left as they are, because their photo changed after the import:"),
                Markup().join(Markup("<li>%s</li>") % name for name in left_alone))
        self.message_post(body=body)
        return True

    def action_reset_draft(self):
        for run in self:
            if run.state != 'checked':
                raise UserError(self.env._("Only a checked photo import can go back to draft."))
            run.line_ids.unlink()
            run.write({'state': 'draft', 'checked_by_id': False, 'checked_on': False})
        return True

    def action_download_template(self):
        self.ensure_one()
        if self.source not in SHEET_SOURCES:
            raise UserError(self.env._("A template is only needed for the spreadsheet sources."))
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s/%s/template_file/employee_photo_import_template.xlsx?download=true'
                   % (self._name, self.id),
            'target': 'self',
        }

    def action_open_photo_cards(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'kx_employee_photo_import.hr_employee_photo_import_line_action')
        action['domain'] = [('import_id', '=', self.id)]
        action['display_name'] = self.env._("Photos of %(reference)s", reference=self.name)
        return action
