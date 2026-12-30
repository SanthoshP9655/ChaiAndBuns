"""
Core app models for CHAI & BUNS.

Contains:
- ContactMessage: Customer inquiries, feedback, or catering requests
"""

from django.db import models

from menu.models import TimeStampedModel


class ContactMessage(TimeStampedModel):
    """Stores messages submitted via the Contact Us section/page."""

    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=15, blank=True)
    subject = models.CharField(max_length=160)
    message = models.TextField()
    is_resolved = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Contact Message'
        verbose_name_plural = 'Contact Messages'
        ordering = ['is_resolved', '-created_at']

    def __str__(self):
        status = 'Resolved' if self.is_resolved else 'Open'
        return f'[{status}] {self.subject} - {self.name}'
