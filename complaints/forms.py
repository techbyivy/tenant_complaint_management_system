from django import forms
from django.core.validators import FileExtensionValidator
from .models import Complaint, ComplaintUpdate

class ComplaintForm(forms.ModelForm):
    class Meta:
        model = Complaint
        fields = ['category', 'title', 'description', 'priority']
        widgets = {
            'description': forms.Textarea(attrs={'rows':4}),
        }

    attachment = forms.FileField(required=False, validators=[
        FileExtensionValidator(['jpg', 'jpeg', 'png', 'pdf'])])

    def clean_attachment(self):
        f = self.cleaned_data.get('attachment')
        if f and f.size > 5 * 1024 * 1024:
            raise forms.ValidationError('Maximum file size is 5 MB.')
        return f

class ComplaintUpdateForm(forms.ModelForm):
    class Meta:
        model = ComplaintUpdate
        fields = ['status', 'note']
        widgets = {
            'note': forms.Textarea(attrs={'rows':3}),
        }
