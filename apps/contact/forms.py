import re

from django import forms
from django.core.exceptions import ValidationError

from .models import ContactMessage

# Single-line fields (name, subject): no control characters at all, so no newlines.
SINGLE_LINE_BAD = re.compile(r"[\x00-\x1f\x7f]")
# Message: newlines and tabs are fine, other control characters are not.
MESSAGE_BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ContactForm(forms.ModelForm):
    # Honeypot: invisible to humans, bots tend to fill it in.
    website = forms.CharField(
        required=False,
        label="Leave this field empty",
        widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}),
    )

    class Meta:
        model = ContactMessage
        fields = ["name", "email", "subject", "message"]
        labels = {
            "name": "Your name",
            "email": "Your email",
            "subject": "Subject",
            "message": "Message",
        }
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "subject": forms.TextInput(attrs={"autocomplete": "off"}),
            "message": forms.Textarea(attrs={"rows": 6}),
        }

    def _clean_single_line(self, field, minimum):
        value = self.cleaned_data[field].strip()
        if SINGLE_LINE_BAD.search(value):
            raise ValidationError("Please use plain text on a single line.")
        if len(value) < minimum:
            raise ValidationError(f"Please enter at least {minimum} characters.")
        return value

    def clean_name(self):
        return self._clean_single_line("name", 2)

    def clean_subject(self):
        return self._clean_single_line("subject", 3)

    def clean_message(self):
        value = self.cleaned_data["message"].strip().replace("\r\n", "\n")
        if MESSAGE_BAD.search(value):
            raise ValidationError("Your message contains unsupported characters.")
        if len(value) < 10:
            raise ValidationError("Please write at least 10 characters.")
        return value