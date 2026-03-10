from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField, FloatField, FileField
from wtforms.validators import DataRequired, Optional

class ReportForm(FlaskForm):
    title = StringField('Title', validators=[Optional()])
    description = TextAreaField('Description', validators=[Optional()])
    waste_type = SelectField('Waste Type', choices=[('plastic','Plastic'),('glass','Glass'),('organic','Organic'),('other','Other')])
    severity = SelectField('Severity', choices=[('low','Low'),('medium','Medium'),('high','High')])
    latitude = FloatField('Latitude', validators=[DataRequired()])
    longitude = FloatField('Longitude', validators=[DataRequired()])
    image = FileField('Photo', validators=[Optional()])
