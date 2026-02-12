"""
Modelos de dados para o sistema de transcrição
Suporta SQLite (desenvolvimento) e PostgreSQL (produção)
"""
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, ForeignKey, Boolean, JSON
from sqlalchemy.orm import relationship
import re
from collections import Counter
from config import STOPWORDS

db = SQLAlchemy()
bcrypt = Bcrypt()


class User(db.Model):
    """Modelo de usuário do sistema"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(120))
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    
    # Relacionamentos
    projects = relationship('Project', backref='owner', lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        """Hash da senha usando bcrypt"""
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
    
    def check_password(self, password):
        """Verifica se a senha está correta"""
        return bcrypt.check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        """Retorna representação em dicionário"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'full_name': self.full_name,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'is_active': self.is_active,
            'projects_count': self.projects.count()
        }


class Project(db.Model):
    """Modelo de projeto de transcrição"""
    __tablename__ = 'projects'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    description = Column(Text)
    audio_directory = Column(String(500), nullable=False)
    additional_directories = Column(JSON, default=list)  # Subpastas adicionais
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    
    # Chave estrangeira
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    
    # Relacionamentos
    transcriptions = relationship('Transcription', backref='project', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self, include_stats=False):
        """Retorna representação em dicionário"""
        data = {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'audio_directory': self.audio_directory,
            'additional_directories': self.additional_directories or [],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'is_active': self.is_active,
            'user_id': self.user_id
        }
        
        if include_stats:
            data['stats'] = self.get_stats()
        
        return data
    
    def get_stats(self):
        """Retorna estatísticas do projeto"""
        transcriptions = self.transcriptions.all()
        total = len(transcriptions)
        completed = sum(1 for t in transcriptions if t.status == 'completed')
        errors = sum(1 for t in transcriptions if t.status == 'error')
        processing = sum(1 for t in transcriptions if t.status == 'processing')
        total_size = sum(t.file_size or 0 for t in transcriptions)
        total_duration = sum(t.duration or 0 for t in transcriptions)
        
        return {
            'total': total,
            'completed': completed,
            'errors': errors,
            'processing': processing,
            'total_size': total_size,
            'total_duration': total_duration,
            'avg_duration': total_duration / total if total > 0 else 0
        }


class Transcription(db.Model):
    """Modelo de transcrição de áudio"""
    __tablename__ = 'transcriptions'
    
    id = Column(Integer, primary_key=True)
    filename = Column(String(500), nullable=False, index=True)
    original_filename = Column(String(500), nullable=False)
    text = Column(Text)
    status = Column(String(20), default='pending', index=True)  # pending, processing, completed, error
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    file_date = Column(DateTime, index=True)  # Data de modificação do arquivo de áudio
    file_size = Column(Integer)
    duration = Column(Float)
    model_used = Column(String(50))  # Qual modelo foi usado
    error_message = Column(Text)
    
    # Chave estrangeira
    project_id = Column(Integer, ForeignKey('projects.id'), nullable=False, index=True)
    
    def to_dict(self):
        """Retorna representação em dicionário"""
        return {
            'id': self.id,
            'filename': self.filename,
            'original_filename': self.original_filename,
            'text': self.text,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'file_date': self.file_date.isoformat() if self.file_date else None,
            'file_size': self.file_size,
            'duration': self.duration,
            'model_used': self.model_used,
            'error_message': self.error_message,
            'project_id': self.project_id
        }


def get_frequent_terms(project_id, limit=20):
    """Retorna termos mais frequentes nas transcrições de um projeto"""
    transcriptions = Transcription.query.filter_by(
        project_id=project_id,
        status='completed'
    ).all()
    
    all_text = ' '.join([t.text for t in transcriptions if t.text])
    
    # Extrair palavras (apenas letras, mínimo 4 caracteres)
    words = re.findall(r'\b[a-záàâãéèêíìîóòôõúùûç]{4,}\b', all_text.lower())
    
    # Filtrar stopwords
    filtered_words = [w for w in words if w not in STOPWORDS]
    
    # Contar frequência
    word_counts = Counter(filtered_words)
    
    return word_counts.most_common(limit)
