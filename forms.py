from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import (BooleanField, PasswordField, SelectField, StringField,
                     TextAreaField, FloatField, ValidationError)
from wtforms.fields import EmailField
from wtforms.validators import (DataRequired, Email, EqualTo, InputRequired, Length,
                                NumberRange, Optional)

from models import User, WASTE_TYPES

IMAGE_TYPES = ['jpg', 'jpeg', 'png', 'gif', 'webp']
IMAGE_MSG = 'Images only (JPG, PNG, GIF or WEBP).'


class ReportForm(FlaskForm):
    title = StringField('Title', validators=[Optional(), Length(max=140)])
    description = TextAreaField('Description', validators=[Optional(), Length(max=2000)])
    waste_type = SelectField('Waste Type', choices=list(WASTE_TYPES.items()))
    severity = SelectField('Severity', choices=[('low', 'Low'), ('medium', 'Medium'), ('high', 'High')])
    latitude = FloatField('Latitude', validators=[
        InputRequired('Pick a location on the map.'), NumberRange(-90, 90, 'Latitude must be between -90 and 90.')])
    longitude = FloatField('Longitude', validators=[
        InputRequired('Pick a location on the map.'), NumberRange(-180, 180, 'Longitude must be between -180 and 180.')])
    image = FileField('Photo', validators=[Optional(), FileAllowed(IMAGE_TYPES, IMAGE_MSG)])


class ProofForm(FlaskForm):
    proof = FileField('Cleanup proof photo', validators=[
        FileRequired('Please attach an "after" photo as proof.'), FileAllowed(IMAGE_TYPES, IMAGE_MSG)])
    note = TextAreaField('Note (optional)', validators=[Optional(), Length(max=500)])


class ReopenForm(FlaskForm):
    note = StringField('Reason', validators=[Optional(), Length(max=300)])


class LoginForm(FlaskForm):
    email = EmailField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Keep me signed in')


class RegisterForm(FlaskForm):
    name = StringField('Full name', validators=[DataRequired(), Length(2, 80)])
    email = EmailField('Email', validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField('Password', validators=[DataRequired(), Length(8, 64, 'Use 8–64 characters.')])
    confirm = PasswordField('Confirm password', validators=[
        DataRequired(), EqualTo('password', 'Passwords do not match.')])
    role = SelectField('I want to join as', choices=[
        ('citizen', 'Citizen — report beach waste'),
        ('volunteer', 'Volunteer — claim & clean reports')])

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.strip().lower()).first():
            raise ValidationError('An account with this email already exists.')
