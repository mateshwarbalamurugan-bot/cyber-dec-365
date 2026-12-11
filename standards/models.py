from django.db import models


class Standard(models.Model):
    name = models.CharField(max_length=120, default='ISO/IEC 27001')
    version = models.CharField(max_length=20, default='2022')
    description = models.TextField(
        blank=True,
        default='Information security, cybersecurity and privacy protection — Information security management systems — Requirements'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('name', 'version')
        ordering = ['name', 'version']

    def __str__(self):
        return f"{self.name}:{self.version}"


class Domain(models.Model):
    standard = models.ForeignKey(Standard, on_delete=models.CASCADE, related_name='domains')
    code = models.CharField(max_length=50, help_text="e.g. Clauses 4-10, A.5, A.6, A.7, A.8")
    name = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'code']

    def __str__(self):
        return f"{self.code} - {self.name}"


class Control(models.Model):
    domain = models.ForeignKey(Domain, on_delete=models.CASCADE, related_name='controls')
    control_id = models.CharField(max_length=50, db_index=True, help_text="e.g. 4.1 or A.5.1")
    title = models.CharField(max_length=255)
    short_description = models.TextField(help_text="Paraphrased concise summary of control expectation")
    required_evidence = models.TextField(blank=True, help_text="Typical recommended objective audit evidence")
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['domain__order', 'order', 'control_id']
        indexes = [
            models.Index(fields=['control_id']),
            models.Index(fields=['domain', 'order']),
        ]

    def __str__(self):
        return f"{self.control_id} {self.title}"
