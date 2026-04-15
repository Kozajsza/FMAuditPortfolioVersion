from django import forms
from .models import Audit, Container, AuditOutput
from django.forms import inlineformset_factory



class AuditForm(forms.ModelForm):
    class Meta:
        model = Audit
        fields = ['customer', 'date', 'auditor',]

class ContainerForm(forms.ModelForm):
    container_type = forms.ChoiceField(
        widget=forms.RadioSelect(attrs={'class': 'sr-only'}), 
        choices=Container.TYPE_CHOICES
    )
    container_stream = forms.ChoiceField(
        widget=forms.RadioSelect(attrs={'class': 'sr-only'}), 
        choices=Container.STREAM_CHOICES
    )

    class Meta:
        model = Container
        fields = ['container_type', 'container_stream', 'weight', 'photo', 'photo2', 'displayed']

    def __init__(self, *args, **kwargs):
        self.audit = kwargs.pop('audit', None)
        super(ContainerForm, self).__init__(*args, **kwargs)
        self.fields['weight'].widget.attrs.update({'placeholder': self.fields['weight'].label, 'class': 'rounded-md w-1/2 text-xl text-center p-4'})

    def save(self, commit=True):
        instance = super(ContainerForm, self).save(commit=False)
        # Only set the audit if this is a new instance, not while updating
        if not instance.pk:  
            instance.audit = self.audit
        if commit:
            instance.save()
        return instance

class AuditOutputForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for output_type in AuditOutput.OUTPUT_CHOICES:
            # Create a decimal field for each output type
            self.fields[f'weight_{output_type[0]}'] = forms.DecimalField(
                required=False,
                max_digits=5, 
                decimal_places=2,
                widget=forms.NumberInput(attrs={'class': 'rounded-md text-2xl w-1/2 text-center p-2'}),
                label=output_type[1]
            )


