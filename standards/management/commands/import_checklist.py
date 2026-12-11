import re
from pathlib import Path
from django.core.management.base import BaseCommand
from standards.models import Standard, Domain, Control
from data.create_sample_excel import SAMPLE_CONTROLS


DOMAIN_METADATA = {
    'clauses 4-10': ('Clauses 4-10', 'Management System Clauses (4–10)', 1),
    'a.5 organizational': ('A.5', 'Organizational Controls', 2),
    'a.6 people': ('A.6', 'People Controls', 3),
    'a.7 physical': ('A.7', 'Physical Controls', 4),
    'a.8 technological': ('A.8', 'Technological Controls', 5),
}


def resolve_domain(raw_clause: str):
    n = (raw_clause or '').strip().lower()
    if 'a.5' in n or 'organizational' in n:
        return DOMAIN_METADATA['a.5 organizational']
    if 'a.6' in n or 'people' in n:
        return DOMAIN_METADATA['a.6 people']
    if 'a.7' in n or 'physical' in n:
        return DOMAIN_METADATA['a.7 physical']
    if 'a.8' in n or 'technological' in n:
        return DOMAIN_METADATA['a.8 technological']
    return DOMAIN_METADATA['clauses 4-10']


class Command(BaseCommand):
    help = "Import ISO/IEC 27001:2022 checklist from data/ISO27001_checklist.xlsx (sheet 'Audit Checklist') with built-in fallback"

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            default='data/ISO27001_checklist.xlsx',
            help='Path to the ISO 27001 checklist Excel file',
        )

    def handle(self, *args, **options):
        file_path = Path(options['file'])
        standard, _ = Standard.objects.get_or_create(
            name="ISO/IEC 27001",
            version="2022",
        )

        rows_data = []
        if file_path.exists():
            try:
                import openpyxl
                wb = openpyxl.load_workbook(file_path, data_only=True)
                sheet_name = "Audit Checklist" if "Audit Checklist" in wb.sheetnames else wb.sheetnames[0]
                ws = wb[sheet_name]
                raw_rows = list(ws.iter_rows(values_only=True))
                for row in raw_rows[1:]:
                    if not row or not any(row):
                        continue
                    clause_sec = str(row[0] or '').strip()
                    control_col = str(row[1] or '').strip()
                    desc = str(row[2] or '').strip()
                    req_ev = str(row[3] or '').strip() if len(row) > 3 else ''
                    if not control_col:
                        continue
                    rows_data.append((clause_sec, control_col, desc, req_ev))
                self.stdout.write(f"Loaded {len(rows_data)} rows from {file_path} (sheet '{sheet_name}').")
            except Exception as exc:
                self.stdout.write(self.style.WARNING(f"Excel import error ({exc}); using built-in fallback controls."))
                rows_data = []

        if not rows_data:
            self.stdout.write(self.style.NOTICE("Using built-in sample of 45+ ISO 27001:2022 controls."))
            rows_data = list(SAMPLE_CONTROLS)

        domains_cache = {}
        created_cnt = 0
        updated_cnt = 0

        for idx, (clause_sec, control_col, desc, req_ev) in enumerate(rows_data, start=1):
            d_code, d_name, d_order = resolve_domain(clause_sec)
            if d_code not in domains_cache:
                domain_obj, _ = Domain.objects.update_or_create(
                    standard=standard,
                    code=d_code,
                    defaults={'name': d_name, 'order': d_order},
                )
                domains_cache[d_code] = domain_obj
            domain_obj = domains_cache[d_code]

            match = re.match(r'^([A-Za-z0-9\.]+)\s*[-:]?\s*(.*)$', control_col)
            if match:
                control_id = match.group(1).strip()
                title = match.group(2).strip() or control_id
            else:
                control_id = control_col[:50]
                title = control_col

            _, created = Control.objects.update_or_create(
                domain=domain_obj,
                control_id=control_id,
                defaults={
                    'title': title,
                    'short_description': desc,
                    'required_evidence': req_ev,
                    'order': idx,
                },
            )
            if created:
                created_cnt += 1
            else:
                updated_cnt += 1

        self.stdout.write(self.style.SUCCESS(
            f"Imported {len(rows_data)} ISO 27001:2022 controls across {len(domains_cache)} domains "
            f"({created_cnt} created, {updated_cnt} updated)."
        ))
