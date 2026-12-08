"""Archivos financieros aportados en el paso 4 de la solicitud de crédito."""
import base64
import binascii

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ConederaCreditFinancialDocument(models.Model):
    _name = 'conedera.credit.financial.document'
    _description = 'Documento financiero adjunto a solicitud de crédito'
    _order = 'id desc'

    application_id = fields.Many2one(
        'conedera.credit.application', string='Solicitud de crédito',
        required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(
        related='application_id.company_id', store=True, readonly=True,
        string='Empresa', index=True)
    document_type = fields.Selection([
        ('tax', 'Declaraciones de IVA e Impuesto a la Renta'),
        ('bank', 'Certificados bancarios de los últimos 6 meses'),
    ], required=True, index=True, string='Tipo de documento')
    file_name = fields.Char(string='Nombre del PDF', required=True)
    file_data = fields.Binary(string='Documento PDF', attachment=True, required=True)
    uploaded_at = fields.Datetime(string='Fecha de carga', default=fields.Datetime.now,
                                  readonly=True, copy=False)

    @api.constrains('file_name', 'file_data')
    def _check_pdf(self):
        for record in self:
            if not record.file_name or not record.file_name.lower().endswith('.pdf'):
                raise ValidationError(_('Solo se admiten archivos con extensión .pdf.'))
            if not record.file_data:
                raise ValidationError(_('Debe adjuntar un archivo PDF válido.'))
            try:
                content = base64.b64decode(record.file_data, validate=True)
            except (ValueError, binascii.Error, TypeError):
                raise ValidationError(_('El PDF adjunto no se pudo interpretar.'))
            if not content.startswith(b'%PDF-'):
                raise ValidationError(_('El archivo adjunto no tiene contenido PDF válido.'))
            if len(content) > 12 * 1024 * 1024:
                raise ValidationError(_('Cada archivo PDF debe tener un tamaño máximo de 12 MB.'))
