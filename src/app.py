from flask import Flask, jsonify, request, send_from_directory
from datetime import datetime
import os
import cv2
import numpy as np
import base64
from io import BytesIO
from PIL import Image
import colorsys
import math
import io

app = Flask(__name__, static_folder='static', static_url_path='/static')

def create_summary_image_with_spots(aggregated_analysis, session_data):
    """Create a summary image showing face with all detected spots from multiple angles"""
    try:
        if not aggregated_analysis or not aggregated_analysis.get('unique_spots'):
            print("DEBUG: No aggregated analysis or unique spots found")
            return None
            
        # Get all unique spots from multi-angle analysis
        unique_spots = aggregated_analysis.get('unique_spots', [])
        confidence_scores = aggregated_analysis.get('confidence_scores', [])
        
        # Get face boundary from the most recent detection or average
        face_data = get_representative_face_bounds(session_data)
        
        if not face_data:
            print("DEBUG: No face data found")
            return None
            
        print(f"DEBUG: Creating summary with {len(unique_spots)} unique spots from {aggregated_analysis.get('total_angles', 0)} angles")
        
        # Create comprehensive summary representation
        summary_info = {
            'face_bounds': face_data,
            'spots_detected': len(unique_spots),
            'angles_analyzed': aggregated_analysis.get('total_angles', 0),
            'total_detections': aggregated_analysis.get('total_detections', 0),
            'spots_coordinates': [
                {
                    'x': spot.get('x', 0),
                    'y': spot.get('y', 0),
                    'width': spot.get('width', 10),
                    'height': spot.get('height', 10),
                    'contrast': spot.get('contrast_ratio', 0.15),
                    'confidence': confidence_scores[i] if i < len(confidence_scores) else 0.5,
                    'detection_count': spot.get('detection_count', 1),
                    'facial_region': spot.get('facial_region', 'unknown_region'),  # Preserve region info
                    'angle_index': spot.get('angle_index', 0)
                } for i, spot in enumerate(unique_spots)
            ]
        }
        
        return summary_info
        
    except Exception as e:
        print(f"DEBUG: Error creating summary image: {str(e)}")
        return None

def get_representative_face_bounds(session_data):
    """Get a representative face boundary from multi-angle data"""
    try:
        multi_angle_spots = session_data.get('multi_angle_spots', [])
        
        if not multi_angle_spots:
            return None
        
        # Find the detection with the largest face area (usually best quality)
        best_face = None
        max_area = 0
        
        for angle_data in multi_angle_spots:
            face = angle_data.get('face', {})
            if face:
                area = face.get('width', 0) * face.get('height', 0)
                if area > max_area:
                    max_area = area
                    best_face = face
        
        # If no face found, create a default boundary
        if not best_face:
            best_face = {'x': 50, 'y': 50, 'width': 200, 'height': 150}
            
        return best_face
        
    except Exception as e:
        print(f"DEBUG: Error getting representative face bounds: {str(e)}")
        return {'x': 50, 'y': 50, 'width': 200, 'height': 150}

def get_user_friendly_region_analysis(region_name, region_data):
    """Convert technical analysis data into user-friendly insights"""
    
    # Define region-specific context and concerns
    region_contexts = {
        'forehead': {
            'display_name': 'Forehead',
            'emoji': '🧠',
            'common_issues': ['acne scars', 'uneven texture', 'fine lines'],
            'care_focus': 'oil control and gentle exfoliation'
        },
        'left_cheek': {
            'display_name': 'Left Cheek',
            'emoji': '😊',
            'common_issues': ['age spots', 'sun damage', 'redness'],
            'care_focus': 'hydration and spot treatment'
        },
        'right_cheek': {
            'display_name': 'Right Cheek', 
            'emoji': '😊',
            'common_issues': ['age spots', 'sun damage', 'redness'],
            'care_focus': 'hydration and spot treatment'
        },
        'nose': {
            'display_name': 'Nose',
            'emoji': '👃',
            'common_issues': ['blackheads', 'enlarged pores', 'oiliness'],
            'care_focus': 'pore care and oil control'
        },
        'chin': {
            'display_name': 'Chin',
            'emoji': '🫦',
            'common_issues': ['acne', 'dark spots', 'texture'],
            'care_focus': 'targeted spot treatment'
        },
        'under_eyes': {
            'display_name': 'Under-Eye Area',
            'emoji': '👀',
            'common_issues': ['dark circles', 'fine lines', 'puffiness'],
            'care_focus': 'gentle care and brightening'
        }
    }
    
    region_context = region_contexts.get(region_name, {
        'display_name': region_name.replace('_', ' ').title(),
        'emoji': '✨',
        'common_issues': ['skin variations'],
        'care_focus': 'general skincare'
    })
    
    quality_score = region_data['quality_score']
    contrast_ratio = region_data['contrast_ratio']
    uniformity_score = region_data['uniformity_score']
    
    # Determine user-friendly severity level
    if quality_score >= 85:
        severity = "excellent"
        severity_emoji = "🌟"
        user_description = f"Your {region_context['display_name'].lower()} looks fantastic! Very even tone with minimal dark spots."
        immediate_action = "Maintain your current routine"
        timeline = "Continue current care"
        concealer_need = "minimal"
    elif quality_score >= 70:
        severity = "good"
        severity_emoji = "✅"
        user_description = f"Your {region_context['display_name'].lower()} shows good skin quality with only minor imperfections."
        immediate_action = f"Light {region_context['care_focus']} will enhance results"
        timeline = "2-4 weeks for improvement"
        concealer_need = "light coverage"
    elif quality_score >= 55:
        severity = "moderate"
        severity_emoji = "⚠️"
        user_description = f"Your {region_context['display_name'].lower()} has some noticeable dark spots that could benefit from targeted care."
        immediate_action = f"Focus on {region_context['care_focus']} with consistent routine"
        timeline = "4-8 weeks for visible improvement"
        concealer_need = "medium coverage"
    elif quality_score >= 40:
        severity = "needs_attention"
        severity_emoji = "🔍"
        user_description = f"Your {region_context['display_name'].lower()} shows several dark spots and uneven tone requiring attention."
        immediate_action = f"Implement targeted {region_context['care_focus']} routine immediately"
        timeline = "8-12 weeks for significant improvement"
        concealer_need = "full coverage"
    else:
        severity = "high_priority"
        severity_emoji = "🚨"
        user_description = f"Your {region_context['display_name'].lower()} has significant dark spot concerns that would benefit from professional guidance."
        immediate_action = "Consider professional skincare consultation + intensive care routine"
        timeline = "12+ weeks with professional guidance"
        concealer_need = "high coverage + color correcting"
    
    # Generate specific product recommendations based on region and severity
    product_recommendations = get_region_specific_products(region_name, severity, region_data)
    
    # Create actionable steps
    action_steps = generate_action_steps(region_name, severity, region_context)
    
    return {
        'region': region_name,
        'display_name': region_context['display_name'],
        'emoji': region_context['emoji'],
        'severity': severity,
        'severity_emoji': severity_emoji,
        'quality_score': quality_score,
        'uniformity_score': uniformity_score,
        'smoothness_score': region_data['smoothness_score'],
        'contrast_level': region_data['contrast_level'],
        'user_description': user_description,
        'immediate_action': immediate_action,
        'timeline': timeline,
        'concealer_need': concealer_need,
        'common_issues': region_context['common_issues'],
        'product_recommendations': product_recommendations,
        'action_steps': action_steps,
        'coordinates': region_data['coordinates']
    }

def get_region_specific_products(region_name, severity, region_data):
    """Get specific product recommendations based on region and severity"""
    
    base_products = {
        'forehead': {
            'cleanser': 'Gentle foaming cleanser with salicylic acid',
            'treatment': 'Niacinamide serum for oil control',
            'moisturizer': 'Lightweight, non-comedogenic moisturizer'
        },
        'left_cheek': {
            'cleanser': 'Gentle cream cleanser',
            'treatment': 'Vitamin C serum for brightness',
            'moisturizer': 'Hydrating face cream with ceramides'
        },
        'right_cheek': {
            'cleanser': 'Gentle cream cleanser', 
            'treatment': 'Vitamin C serum for brightness',
            'moisturizer': 'Hydrating face cream with ceramides'
        },
        'nose': {
            'cleanser': 'Deep cleansing foam',
            'treatment': 'BHA exfoliant for pores',
            'moisturizer': 'Gel-based moisturizer'
        },
        'chin': {
            'cleanser': 'Gentle foaming cleanser',
            'treatment': 'Retinol serum (start slow)',
            'moisturizer': 'Balancing moisturizer'
        },
        'under_eyes': {
            'cleanser': 'Gentle micellar water',
            'treatment': 'Eye cream with caffeine/vitamin K',
            'moisturizer': 'Gentle eye moisturizer'
        }
    }
    
    region_products = base_products.get(region_name, base_products['left_cheek'])
    
    # Adjust based on severity
    if severity in ['needs_attention', 'high_priority']:
        if region_name in ['forehead', 'chin']:
            region_products['treatment'] = 'Stronger acne treatment + dark spot corrector'
        else:
            region_products['treatment'] = 'Dark spot corrector serum + hydroquinone (consult dermatologist)'
    
    return region_products

def generate_action_steps(region_name, severity, region_context):
    """Generate step-by-step action plan for users"""
    
    base_steps = [
        "Cleanse gently twice daily",
        f"Apply targeted treatment to {region_context['display_name'].lower()}",
        "Moisturize consistently",
        "Use SPF 30+ daily (most important!)"
    ]
    
    if severity in ['moderate', 'needs_attention', 'high_priority']:
        base_steps.insert(2, "Use gentle exfoliation 2x/week")
        if region_name == 'under_eyes':
            base_steps.append("Consider eye cream with peptides")
        else:
            base_steps.append("Spot-treat dark areas nightly")
    
    if severity in ['needs_attention', 'high_priority']:
        base_steps.append("Track progress with weekly photos")
        base_steps.append("Consider professional consultation if no improvement in 8 weeks")
    
    return base_steps

# Add debug logging for all requests
@app.before_request
def log_request():
    print(f"DEBUG: {request.method} {request.path} - {datetime.now()}")

# Test endpoint
@app.route('/api/test', methods=['GET', 'POST'])
def test_endpoint():
    print("DEBUG: Test endpoint called")
    return jsonify({'status': 'working', 'timestamp': datetime.now().isoformat()})

# Global storage for real-time tracking data with multi-angle support
latest_realtime_data = {
    'spots': [],
    'face': None,
    'timestamp': None,
    'total_spots_tracked': 0,
    'multi_angle_spots': [],  # Store spots from different angles
    'face_positions': [],     # Store different face positions/angles
    'session_frames': 0,      # Count of analysis frames
    'aggregated_spots': []    # Final aggregated unique spots
}

# Concealer shade database with popular brands
CONCEALER_DATABASE = {
    'very_light': {
        'undertone_warm': [
            {'brand': 'Tarte Shape Tape', 'shade': '8B Fair Beige', 'hex': '#F7E8D7'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Gobi', 'hex': '#F8E4C1'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '10WY', 'hex': '#F5E1C4'}
        ],
        'undertone_cool': [
            {'brand': 'Tarte Shape Tape', 'shade': '8N Fair Neutral', 'hex': '#F9E9DA'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Siberia', 'hex': '#FBE6D2'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '05CP', 'hex': '#F7E3D0'}
        ],
        'undertone_neutral': [
            {'brand': 'Tarte Shape Tape', 'shade': '10N Fair-Light Neutral', 'hex': '#F6E2C7'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Ivory', 'hex': '#F5DCC9'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '08NN', 'hex': '#F4DFC6'}
        ]
    },
    'light': {
        'undertone_warm': [
            {'brand': 'Tarte Shape Tape', 'shade': '12B Fair-Light Beige', 'hex': '#F5DEB3'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Vanilla', 'hex': '#F5E6D3'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '20WY', 'hex': '#F2D2A9'}
        ],
        'undertone_cool': [
            {'brand': 'Tarte Shape Tape', 'shade': '12N Fair-Light Neutral', 'hex': '#F5DDB0'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Chantilly', 'hex': '#FAE5CA'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '10NN', 'hex': '#F0D5B7'}
        ],
        'undertone_neutral': [
            {'brand': 'Tarte Shape Tape', 'shade': '16N Light-Medium Neutral', 'hex': '#EDBF85'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Custard', 'hex': '#F2D2A9'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '20NN', 'hex': '#EFCAA4'}
        ]
    },
    'medium': {
        'undertone_warm': [
            {'brand': 'Tarte Shape Tape', 'shade': '27S Light-Medium Sand', 'hex': '#DEB887'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Honey', 'hex': '#D4A574'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '40WY', 'hex': '#D2A368'}
        ],
        'undertone_cool': [
            {'brand': 'Tarte Shape Tape', 'shade': '29N Medium Neutral', 'hex': '#D4A574'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Amande', 'hex': '#D1A46E'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '30CP', 'hex': '#C99A68'}
        ],
        'undertone_neutral': [
            {'brand': 'Tarte Shape Tape', 'shade': '22B Light Beige', 'hex': '#E6B88A'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Ginger', 'hex': '#DFA876'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '30NN', 'hex': '#D6A574'}
        ]
    },
    'dark': {
        'undertone_warm': [
            {'brand': 'Tarte Shape Tape', 'shade': '44H Medium-Tan Honey', 'hex': '#B8885A'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Hazelnut', 'hex': '#B5824F'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '70WY', 'hex': '#A67849'}
        ],
        'undertone_cool': [
            {'brand': 'Tarte Shape Tape', 'shade': '42N Medium-Tan Neutral', 'hex': '#B5824F'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Walnut', 'hex': '#A67849'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '60CP', 'hex': '#9D7043'}
        ],
        'undertone_neutral': [
            {'brand': 'Tarte Shape Tape', 'shade': '35N Medium-Tan Neutral', 'hex': '#C4965F'},
            {'brand': 'NARS Radiant Creamy', 'shade': 'Caramel', 'hex': '#B8885A'},
            {'brand': 'Urban Decay Stay Naked', 'shade': '50NN', 'hex': '#B5824F'}
        ]
    }
}

def get_facial_regions_map(face_bounds):
    """Create detailed facial region boundaries for accurate spot mapping with full face coverage"""
    try:
        x, y, w, h = face_bounds['x'], face_bounds['y'], face_bounds['width'], face_bounds['height']
        
        # Define comprehensive facial regions that cover the entire face area
        regions = {
            'forehead': {
                'x': x + int(w * 0.1),
                'y': y,
                'width': int(w * 0.8),
                'height': int(h * 0.35),
                'center_x': x + w//2,
                'center_y': y + int(h * 0.175)
            },
            'left_eye_area': {
                'x': x + int(w * 0.05),
                'y': y + int(h * 0.2),
                'width': int(w * 0.4),
                'height': int(h * 0.2),
                'center_x': x + int(w * 0.25),
                'center_y': y + int(h * 0.3)
            },
            'right_eye_area': {
                'x': x + int(w * 0.55),
                'y': y + int(h * 0.2),
                'width': int(w * 0.4),
                'height': int(h * 0.2),
                'center_x': x + int(w * 0.75),
                'center_y': y + int(h * 0.3)
            },
            'under_left_eye': {
                'x': x + int(w * 0.05),
                'y': y + int(h * 0.35),
                'width': int(w * 0.4),
                'height': int(h * 0.15),
                'center_x': x + int(w * 0.25),
                'center_y': y + int(h * 0.425)
            },
            'under_right_eye': {
                'x': x + int(w * 0.55),
                'y': y + int(h * 0.35),
                'width': int(w * 0.4),
                'height': int(h * 0.15),
                'center_x': x + int(w * 0.75),
                'center_y': y + int(h * 0.425)
            },
            'nose_bridge': {
                'x': x + int(w * 0.35),
                'y': y + int(h * 0.3),
                'width': int(w * 0.3),
                'height': int(h * 0.2),
                'center_x': x + w//2,
                'center_y': y + int(h * 0.4)
            },
            'nose': {
                'x': x + int(w * 0.35),
                'y': y + int(h * 0.45),
                'width': int(w * 0.3),
                'height': int(h * 0.15),
                'center_x': x + w//2,
                'center_y': y + int(h * 0.525)
            },
            'left_cheek': {
                'x': x,
                'y': y + int(h * 0.4),
                'width': int(w * 0.45),
                'height': int(h * 0.35),
                'center_x': x + int(w * 0.225),
                'center_y': y + int(h * 0.575)
            },
            'right_cheek': {
                'x': x + int(w * 0.55),
                'y': y + int(h * 0.4),
                'width': int(w * 0.45),
                'height': int(h * 0.35),
                'center_x': x + int(w * 0.775),
                'center_y': y + int(h * 0.575)
            },
            'upper_lip': {
                'x': x + int(w * 0.25),
                'y': y + int(h * 0.6),
                'width': int(w * 0.5),
                'height': int(h * 0.15),
                'center_x': x + w//2,
                'center_y': y + int(h * 0.675)
            },
            'chin': {
                'x': x + int(w * 0.15),
                'y': y + int(h * 0.75),
                'width': int(w * 0.7),
                'height': int(h * 0.25),
                'center_x': x + w//2,
                'center_y': y + int(h * 0.875)
            },
            'jawline_left': {
                'x': x,
                'y': y + int(h * 0.6),
                'width': int(w * 0.3),
                'height': int(h * 0.3),
                'center_x': x + int(w * 0.15),
                'center_y': y + int(h * 0.75)
            },
            'jawline_right': {
                'x': x + int(w * 0.7),
                'y': y + int(h * 0.6),
                'width': int(w * 0.3),
                'height': int(h * 0.3),
                'center_x': x + int(w * 0.85),
                'center_y': y + int(h * 0.75)
            }
        }
        
        return regions
        
    except Exception as e:
        print(f"DEBUG: Error creating facial regions map: {str(e)}")
        return {}

def classify_spot_region(spot, face_bounds):
    """Classify which facial region a spot belongs to with improved accuracy"""
    try:
        regions_map = get_facial_regions_map(face_bounds)
        spot_center_x = spot['x'] + spot['width'] // 2
        spot_center_y = spot['y'] + spot['height'] // 2
        
        # Track best matches for overlapping regions
        matches = []
        
        # Check which regions the spot center falls into
        for region_name, region_bounds in regions_map.items():
            rx, ry = region_bounds['x'], region_bounds['y']
            rw, rh = region_bounds['width'], region_bounds['height']
            
            if (rx <= spot_center_x <= rx + rw and 
                ry <= spot_center_y <= ry + rh):
                
                # Calculate distance from region center for tie-breaking
                region_center_x = region_bounds['center_x']
                region_center_y = region_bounds['center_y']
                distance = ((spot_center_x - region_center_x) ** 2 + (spot_center_y - region_center_y) ** 2) ** 0.5
                
                matches.append((region_name, distance))
        
        if matches:
            # Return the region with minimum distance to center (most likely region)
            best_match = min(matches, key=lambda x: x[1])
            best_region = best_match[0]
            return best_region
        else:
            # If no exact match, try to classify based on general position within face
            face_x, face_y = face_bounds['x'], face_bounds['y']
            face_w, face_h = face_bounds['width'], face_bounds['height']
            
            # Calculate relative position within face
            rel_x = (spot_center_x - face_x) / face_w
            rel_y = (spot_center_y - face_y) / face_h
            
            # Use relative positioning for fallback classification
            if rel_y < 0.3:
                return 'forehead'
            elif rel_y < 0.5:
                if rel_x < 0.3:
                    return 'left_cheek'
                elif rel_x > 0.7:
                    return 'right_cheek'
                else:
                    return 'nose'
            elif rel_y < 0.75:
                if rel_x < 0.4:
                    return 'left_cheek'
                elif rel_x > 0.6:
                    return 'right_cheek'
                else:
                    return 'upper_lip'
            else:
                return 'chin'
        
    except Exception as e:
        print(f"DEBUG: Error classifying spot region: {str(e)}")
        return 'unknown_region'

def analyze_skin_tone(face_roi):
    """Enhanced skin tone analysis with improved accuracy"""
    try:
        # Convert to RGB and HSV for better analysis
        face_rgb = cv2.cvtColor(face_roi, cv2.COLOR_BGR2RGB)
        face_hsv = cv2.cvtColor(face_roi, cv2.COLOR_BGR2HSV)
        
        # Focus on multiple skin regions for better accuracy
        h, w = face_rgb.shape[:2]
        
        # Define multiple sampling regions to avoid eyes, mouth, etc.
        sampling_regions = [
            face_rgb[int(h*0.25):int(h*0.45), int(w*0.3):int(w*0.7)],   # Upper cheeks/forehead
            face_rgb[int(h*0.45):int(h*0.65), int(w*0.15):int(w*0.4)],   # Left cheek
            face_rgb[int(h*0.45):int(h*0.65), int(w*0.6):int(w*0.85)],   # Right cheek
            face_rgb[int(h*0.65):int(h*0.8), int(w*0.35):int(w*0.65)],    # Lower face/jaw
        ]
        
        # Collect color samples from all regions
        all_colors = []
        for region in sampling_regions:
            if region.size > 0:
                # Reshape and filter out extreme values
                region_colors = region.reshape(-1, 3)
                # Remove very dark or very bright pixels (likely shadows/highlights)
                mask = np.all((region_colors > 50) & (region_colors < 240), axis=1)
                filtered_colors = region_colors[mask]
                if len(filtered_colors) > 0:
                    all_colors.append(filtered_colors)
        
        if not all_colors:
            return {'rgb': [195, 155, 128], 'hex': '#C39B80', 'category': 'medium', 'undertone': 'neutral'}
        
        # Combine all color samples
        combined_colors = np.vstack(all_colors)
        
        # Calculate median color (more robust than mean)
        median_color = np.median(combined_colors, axis=0).astype(int)
        
        # Analyze undertone using RGB ratios
        r, g, b = median_color
        
        # Enhanced undertone detection
        red_ratio = r / (r + g + b)
        green_ratio = g / (r + g + b)
        blue_ratio = b / (r + g + b)
        
        # Determine undertone
        if red_ratio > 0.38 and (r - g) > 10:
            undertone = 'warm'
        elif blue_ratio > 0.28 and (b - r) > 5:
            undertone = 'cool'
        else:
            undertone = 'neutral'
        
        # Determine skin category based on lightness
        lightness = (r + g + b) / 3
        if lightness > 200:
            category = 'very_light'
        elif lightness > 160:
            category = 'light'
        elif lightness > 120:
            category = 'medium'
        else:
            category = 'dark'
        
        # Convert to hex
        hex_color = '#{:02x}{:02x}{:02x}'.format(r, g, b)
        
        return {
            'rgb': [int(r), int(g), int(b)],
            'hex': hex_color,
            'category': category,
            'undertone': undertone,
            'lightness': float(lightness),
            'red_ratio': float(red_ratio),
            'green_ratio': float(green_ratio),
            'blue_ratio': float(blue_ratio)
        }
        
    except Exception as e:
        print(f"DEBUG: Skin tone analysis error: {str(e)}")
        return {'rgb': [195, 155, 128], 'hex': '#C39B80', 'category': 'medium', 'undertone': 'neutral'}
        spot_center_y = spot['y'] + spot['height'] // 2
        
        # Check which region the spot center falls into
        for region_name, region_bounds in regions_map.items():
            rx, ry = region_bounds['x'], region_bounds['y']
            rw, rh = region_bounds['width'], region_bounds['height']
            
            if (rx <= spot_center_x <= rx + rw and 
                ry <= spot_center_y <= ry + rh):
                return region_name
        
        # Default fallback
        return 'unknown_region'
        
    except Exception as e:
        print(f"DEBUG: Error classifying spot region: {str(e)}")
        return 'unknown_region'
    """Enhanced skin tone analysis with improved accuracy"""
    try:
        # Convert to RGB and HSV for better analysis
        face_rgb = cv2.cvtColor(face_roi, cv2.COLOR_BGR2RGB)
        face_hsv = cv2.cvtColor(face_roi, cv2.COLOR_BGR2HSV)
        
        # Focus on multiple skin regions for better accuracy
        h, w = face_rgb.shape[:2]
        
        # Define multiple sampling regions to avoid eyes, mouth, etc.
        sampling_regions = [
            face_rgb[int(h*0.25):int(h*0.45), int(w*0.3):int(w*0.7)],   # Upper cheeks/forehead
            face_rgb[int(h*0.45):int(h*0.65), int(w*0.15):int(w*0.4)],   # Left cheek
            face_rgb[int(h*0.45):int(h*0.65), int(w*0.6):int(w*0.85)],   # Right cheek
            face_rgb[int(h*0.65):int(h*0.8), int(w*0.35):int(w*0.65)],    # Lower face/jaw
        ]
        
        # Collect RGB values from all valid regions
        all_r, all_g, all_b = [], [], []
        
        for region in sampling_regions:
            if region.size > 0:
                # Filter out extreme values (likely shadows or highlights)
                r_vals = region[:,:,0].flatten()
                g_vals = region[:,:,1].flatten()
                b_vals = region[:,:,2].flatten()
                
                # Remove outliers (bottom 10% and top 10%)
                for vals in [r_vals, g_vals, b_vals]:
                    vals_sorted = np.sort(vals)
                    lower_bound = vals_sorted[int(len(vals_sorted) * 0.1)]
                    upper_bound = vals_sorted[int(len(vals_sorted) * 0.9)]
                    
                    if vals is r_vals:
                        filtered_r = r_vals[(r_vals >= lower_bound) & (r_vals <= upper_bound)]
                        all_r.extend(filtered_r)
                    elif vals is g_vals:
                        filtered_g = g_vals[(g_vals >= lower_bound) & (g_vals <= upper_bound)]
                        all_g.extend(filtered_g)
                    else:
                        filtered_b = b_vals[(b_vals >= lower_bound) & (b_vals <= upper_bound)]
                        all_b.extend(filtered_b)
        
        if not all_r:  # Fallback if no valid regions
            center_region = face_rgb[int(h*0.3):int(h*0.7), int(w*0.25):int(w*0.75)]
            all_r = center_region[:,:,0].flatten()
            all_g = center_region[:,:,1].flatten()
            all_b = center_region[:,:,2].flatten()
        
        # Calculate robust averages
        avg_r = int(np.median(all_r))  # Use median for better outlier resistance
        avg_g = int(np.median(all_g))
        avg_b = int(np.median(all_b))
        
        # Enhanced skin tone categorization using ITA (Individual Typology Angle)
        # Convert to LAB color space for better skin tone classification
        lab_color = cv2.cvtColor(np.uint8([[[avg_b, avg_g, avg_r]]]), cv2.COLOR_BGR2LAB)[0][0]
        L = lab_color[0]
        A = lab_color[1] - 128  # Center around 0
        B = lab_color[2] - 128  # Center around 0
        
        # Calculate ITA (Individual Typology Angle)
        ita = (math.atan2(A, B) * 180 / math.pi)
        
        # Corrected luminance calculation using weighted RGB (more accurate than simple average)
        # Standard luminance formula: 0.299*R + 0.587*G + 0.114*B
        luminance = (0.299 * avg_r + 0.587 * avg_g + 0.114 * avg_b)
        
        # Fixed skin tone categorization with proper thresholds for fair skin
        # These thresholds are based on actual skin tone research
        if luminance > 200:  # Very fair/pale skin
            tone_category = 'very_light'
        elif luminance > 170:  # Fair/light skin  
            tone_category = 'light'
        elif luminance > 130:  # Medium/olive skin
            tone_category = 'medium'
        elif luminance > 90:   # Tan/caramel skin
            tone_category = 'tan'
        else:                  # Dark/deep skin
            tone_category = 'dark'
        
        # Keep very_light as separate category for better matching
        concealer_category = tone_category
        if tone_category == 'tan':
            concealer_category = 'dark'  # Only map tan to dark for concealer
        
        # Enhanced undertone detection using multiple methods
        # Method 1: RGB ratios
        red_intensity = avg_r / (avg_r + avg_g + avg_b)
        yellow_intensity = avg_g / (avg_r + avg_g + avg_b)
        blue_intensity = avg_b / (avg_r + avg_g + avg_b)
        
        # Method 2: HSV analysis
        hsv_region = face_hsv[int(h*0.3):int(h*0.7), int(w*0.25):int(w*0.75)]
        avg_hue = np.median(hsv_region[:,:,0])
        
        # Combine methods for undertone detection
        warm_score = 0
        cool_score = 0
        
        # RGB-based scoring
        if red_intensity > yellow_intensity:
            warm_score += 1
        if yellow_intensity > blue_intensity:
            warm_score += 1
        if blue_intensity > red_intensity:
            cool_score += 1
            
        # HSV-based scoring (hue analysis)
        if 5 <= avg_hue <= 25:  # Orange-yellow hues
            warm_score += 2
        elif 95 <= avg_hue <= 135:  # Blue-green hues
            cool_score += 2
        elif 25 < avg_hue < 95:  # Yellow-green (could be neutral)
            pass  # neutral
            
        # Lab-based scoring using ITA
        if ita > 15:  # More yellow
            warm_score += 1
        elif ita < -15:  # More blue/pink
            cool_score += 1
            
        # Determine final undertone
        if warm_score > cool_score + 1:
            undertone = 'undertone_warm'
            undertone_name = 'warm'
        elif cool_score > warm_score + 1:
            undertone = 'undertone_cool'
            undertone_name = 'cool'
        else:
            undertone = 'undertone_neutral'
            undertone_name = 'neutral'
        
        return {
            'category': concealer_category,
            'tone_detail': tone_category,
            'undertone': undertone,
            'undertone_name': undertone_name,
            'rgb': [avg_r, avg_g, avg_b],
            'hex': f"#{avg_r:02x}{avg_g:02x}{avg_b:02x}",
            'luminance': float(luminance),
            'ita_score': float(ita),
            'analysis_confidence': min(100, len(all_r) / 1000 * 100)  # Confidence based on sample size
        }
        
    except Exception as e:
        # Enhanced fallback with better default values
        return {
            'category': 'medium',
            'tone_detail': 'medium',
            'undertone': 'undertone_neutral',
            'undertone_name': 'neutral',
            'rgb': [180, 150, 120],
            'hex': '#B49678',
            'luminance': 150.0,
            'ita_score': 0.0,
            'analysis_confidence': 50
        }

def analyze_facial_zones(face_roi):
    """Analyze different zones of the face for varying skin tones"""
    try:
        face_rgb = cv2.cvtColor(face_roi, cv2.COLOR_BGR2RGB)
        h, w = face_rgb.shape[:2]
        
        # Define facial zones
        zones = {
            'forehead': face_rgb[int(h*0.1):int(h*0.35), int(w*0.2):int(w*0.8)],
            'cheeks_left': face_rgb[int(h*0.35):int(h*0.7), int(w*0.1):int(w*0.45)],
            'cheeks_right': face_rgb[int(h*0.35):int(h*0.7), int(w*0.55):int(w*0.9)],
            'nose': face_rgb[int(h*0.35):int(h*0.65), int(w*0.4):int(w*0.6)],
            'chin': face_rgb[int(h*0.7):int(h*0.9), int(w*0.3):int(w*0.7)]
        }
        
        zone_colors = {}
        for zone_name, zone_region in zones.items():
            if zone_region.size > 0:
                avg_r = np.mean(zone_region[:,:,0])
                avg_g = np.mean(zone_region[:,:,1])
                avg_b = np.mean(zone_region[:,:,2])
                
                zone_colors[zone_name] = {
                    'rgb': [int(avg_r), int(avg_g), int(avg_b)],
                    'hex': f"#{int(avg_r):02x}{int(avg_g):02x}{int(avg_b):02x}",
                    'luminance': float((avg_r + avg_g + avg_b) / 3)
                }
        
        return zone_colors
        
    except Exception as e:
        return {}

def analyze_facial_contrast_variations(face_roi):
    """Analyze dark spot contrast variations across facial regions."""
    try:
        # Convert to grayscale for intensity analysis
        gray_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)
        h, w = gray_face.shape
        
        # Apply slight blur to reduce noise while preserving contrast patterns
        blurred = cv2.GaussianBlur(gray_face, (3, 3), 0)
        
        # Define facial regions for dark spot analysis
        regions = {
            'forehead': {
                'area': blurred[int(h*0.1):int(h*0.35), int(w*0.2):int(w*0.8)],
                'coordinates': {'x': int(w*0.2), 'y': int(h*0.1), 'width': int(w*0.6), 'height': int(h*0.25)}
            },
            'left_cheek': {
                'area': blurred[int(h*0.35):int(h*0.7), int(w*0.1):int(w*0.45)],
                'coordinates': {'x': int(w*0.1), 'y': int(h*0.35), 'width': int(w*0.35), 'height': int(h*0.35)}
            },
            'right_cheek': {
                'area': blurred[int(h*0.35):int(h*0.7), int(w*0.55):int(w*0.9)],
                'coordinates': {'x': int(w*0.55), 'y': int(h*0.35), 'width': int(w*0.35), 'height': int(h*0.35)}
            },
            'nose': {
                'area': blurred[int(h*0.35):int(h*0.65), int(w*0.4):int(w*0.6)],
                'coordinates': {'x': int(w*0.4), 'y': int(h*0.35), 'width': int(w*0.2), 'height': int(h*0.3)}
            },
            'chin': {
                'area': blurred[int(h*0.7):int(h*0.9), int(w*0.3):int(w*0.7)],
                'coordinates': {'x': int(w*0.3), 'y': int(h*0.7), 'width': int(w*0.4), 'height': int(h*0.2)}
            },
            'under_eyes': {
                'area': blurred[int(h*0.3):int(h*0.45), int(w*0.25):int(w*0.75)],
                'coordinates': {'x': int(w*0.25), 'y': int(h*0.3), 'width': int(w*0.5), 'height': int(h*0.15)}
            }
        }
        
        dark_spot_analysis = {}
        overall_contrast_scores = []
        
        for region_name, region_data in regions.items():
            region_area = region_data['area']
            
            if region_area.size == 0:
                continue
                
            # Calculate regional statistics
            mean_intensity = np.mean(region_area)
            std_intensity = np.std(region_area)
            min_intensity = np.min(region_area)
            max_intensity = np.max(region_area)
            
            # Calculate contrast ratio (higher = more variation)
            intensity_range = max_intensity - min_intensity
            contrast_ratio = intensity_range / (mean_intensity + 1e-6)
            
            # Calculate local contrast using Laplacian (edge detection)
            laplacian = cv2.Laplacian(region_area, cv2.CV_64F)
            laplacian_variance = np.var(laplacian)  # Higher = more texture/spots
            
            # Calculate uniformity score (0-100, higher = more uniform)
            uniformity_score = max(0, 100 - (std_intensity * 2))  # Inverse of standard deviation
            
            # Calculate skin smoothness (based on local variations)
            smoothness_score = max(0, 100 - (laplacian_variance / 10))
            
            # Overall skin quality score for this region
            quality_score = (uniformity_score + smoothness_score) / 2
            
            # Categorize contrast level
            if contrast_ratio < 0.3:
                contrast_level = "low"
                description = "Very uniform skin tone"
            elif contrast_ratio < 0.6:
                contrast_level = "moderate" 
                description = "Some tonal variations present"
            elif contrast_ratio < 0.9:
                contrast_level = "high"
                description = "Noticeable skin irregularities"
            else:
                contrast_level = "very_high"
                description = "Significant skin texture variations"
            
            region_analysis = {
                'mean_intensity': float(mean_intensity),
                'contrast_ratio': float(contrast_ratio),
                'uniformity_score': float(uniformity_score),
                'smoothness_score': float(smoothness_score),
                'quality_score': float(quality_score),
                'contrast_level': contrast_level,
                'description': description,
                'standard_deviation': float(std_intensity),
                'intensity_range': float(intensity_range),
                'texture_variance': float(laplacian_variance),
                'coordinates': region_data['coordinates']
            }
            
            dark_spot_analysis[region_name] = region_analysis
            overall_contrast_scores.append(contrast_ratio)
        
        # Calculate overall dark spot metrics
        overall_spots = {
            'average_contrast': float(np.mean(overall_contrast_scores)),
            'max_contrast_region': max(dark_spot_analysis.keys(), 
                                     key=lambda k: dark_spot_analysis[k]['contrast_ratio']),
            'most_uniform_region': max(dark_spot_analysis.keys(),
                                     key=lambda k: dark_spot_analysis[k]['uniformity_score']),
            'overall_skin_quality': float(np.mean([r['quality_score'] for r in dark_spot_analysis.values()])),
            'total_regions_analyzed': len(dark_spot_analysis)
        }
        
        return {
            'regional_analysis': dark_spot_analysis,
            'overall_metrics': overall_spots,
            'analysis_type': 'dark_spot_contrast',
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        print(f"Contrast analysis error: {str(e)}")
        return {
            'regional_analysis': {},
            'overall_metrics': {
                'average_contrast': 0.0,
                'max_contrast_region': 'unknown',
                'most_uniform_region': 'unknown', 
                'overall_skin_quality': 50.0,
                'total_regions_analyzed': 0
            },
            'analysis_type': 'contrast_variation',
            'error': str(e)
        }

def get_contrast_based_concealer_recommendations(regional_analysis, skin_tone_data, facial_zones):
    """Generate concealer recommendations based on contrast analysis results"""
    try:
        print(f"DEBUG: Starting concealer recommendations with {len(regional_analysis)} regions")
        recommendations = {}
        
        # Enhanced concealer database with REAL products from online retailers
        concealer_products = {
            'color_correcting': [
                {
                    'brand': 'Urban Decay', 
                    'product': 'All Nighter Waterproof Full-Coverage Concealer', 
                    'price': '$32', 
                    'coverage': 'full', 
                    'undertone': 'various', 
                    'best_for': 'high_contrast',
                    'where_to_buy': ['Sephora', 'Ulta', 'Amazon'],
                    'rating': '4.3/5',
                    'key_features': ['Waterproof', '12-hour wear', 'Full coverage']
                },
                {
                    'brand': 'Tarte', 
                    'product': 'Shape Tape Contour Concealer', 
                    'price': '$29', 
                    'coverage': 'full', 
                    'undertone': 'various', 
                    'best_for': 'texture_issues',
                    'where_to_buy': ['Sephora', 'Ulta', 'Tarte.com'],
                    'rating': '4.5/5',
                    'key_features': ['Vegan', 'Long-wearing', 'Non-comedogenic']
                },
                {
                    'brand': 'NARS', 
                    'product': 'Radiant Creamy Concealer', 
                    'price': '$32', 
                    'coverage': 'medium-full', 
                    'undertone': 'various', 
                    'best_for': 'smoothing',
                    'where_to_buy': ['Sephora', 'NARS.com', 'Nordstrom'],
                    'rating': '4.4/5',
                    'key_features': ['Radiant finish', 'Buildable coverage', 'Lightweight']
                }
            ],
            'light_coverage': [
                {
                    'brand': 'Glossier', 
                    'product': 'Stretch Concealer', 
                    'price': '$22', 
                    'coverage': 'light', 
                    'undertone': 'neutral', 
                    'best_for': 'natural_look',
                    'where_to_buy': ['Glossier.com', 'Sephora'],
                    'rating': '4.2/5',
                    'key_features': ['Dewy finish', 'Flexible formula', 'Natural coverage']
                },
                {
                    'brand': 'Rare Beauty', 
                    'product': 'Liquid Touch Weightless Concealer', 
                    'price': '$21', 
                    'coverage': 'light-medium', 
                    'undertone': 'various', 
                    'best_for': 'daily_wear',
                    'where_to_buy': ['Sephora', 'Ulta', 'RareBeauty.com'],
                    'rating': '4.3/5',
                    'key_features': ['Weightless feel', 'Natural finish', 'Clean beauty']
                },
                {
                    'brand': 'Maybelline', 
                    'product': 'Fit Me Concealer', 
                    'price': '$8.99', 
                    'coverage': 'medium', 
                    'undertone': 'various', 
                    'best_for': 'budget_friendly',
                    'where_to_buy': ['CVS', 'Walgreens', 'Target', 'Amazon'],
                    'rating': '4.1/5',
                    'key_features': ['Drugstore price', 'Good shade range', 'Non-comedogenic']
                }
            ],
            'heavy_duty': [
                {
                    'brand': 'Dermacol', 
                    'product': 'Make-Up Cover', 
                    'price': '$12', 
                    'coverage': 'full', 
                    'undertone': 'various', 
                    'best_for': 'severe_contrast',
                    'where_to_buy': ['Amazon', 'eBay', 'Beauty supply stores'],
                    'rating': '4.6/5',
                    'key_features': ['Extreme coverage', 'Waterproof', 'Professional use']
                },
                {
                    'brand': 'Make Up For Ever', 
                    'product': 'Full Cover Concealer', 
                    'price': '$28', 
                    'coverage': 'full', 
                    'undertone': 'cool/warm', 
                    'best_for': 'problem_areas',
                    'where_to_buy': ['Sephora', 'MUFE.com', 'Ulta'],
                    'rating': '4.4/5',
                    'key_features': ['Professional formula', 'High pigmentation', 'Long-lasting']
                },
                {
                    'brand': 'Estée Lauder', 
                    'product': 'Double Wear Stay-in-Place Flawless Wear Concealer', 
                    'price': '$26', 
                    'coverage': 'full', 
                    'undertone': 'various', 
                    'best_for': 'long_wear',
                    'where_to_buy': ['Sephora', 'Macy\'s', 'EsteeLauder.com'],
                    'rating': '4.2/5',
                    'key_features': ['24-hour wear', 'Transfer-resistant', 'Buildable']
                }
            ],
            'budget_friendly': [
                {
                    'brand': 'e.l.f.', 
                    'product': 'HD Lifting Concealer', 
                    'price': '$6', 
                    'coverage': 'medium', 
                    'undertone': 'various', 
                    'best_for': 'budget',
                    'where_to_buy': ['Target', 'CVS', 'ELF.com', 'Amazon'],
                    'rating': '4.0/5',
                    'key_features': ['Very affordable', 'Cruelty-free', 'HD finish']
                },
                {
                    'brand': 'NYX Professional', 
                    'product': 'HD Photogenic Concealer Wand', 
                    'price': '$5.99', 
                    'coverage': 'medium', 
                    'undertone': 'various', 
                    'best_for': 'students',
                    'where_to_buy': ['Ulta', 'CVS', 'Target', 'Amazon'],
                    'rating': '3.9/5',
                    'key_features': ['Budget-friendly', 'Easy application', 'Photogenic']
                }
            ],
            'luxury': [
                {
                    'brand': 'Tom Ford', 
                    'product': 'Concealing Pen', 
                    'price': '$58', 
                    'coverage': 'medium-full', 
                    'undertone': 'various', 
                    'best_for': 'luxury_experience',
                    'where_to_buy': ['Sephora', 'Nordstrom', 'TomFord.com'],
                    'rating': '4.3/5',
                    'key_features': ['Luxury formula', 'Precise application', 'High-end packaging']
                },
                {
                    'brand': 'La Mer', 
                    'product': 'The Concealer', 
                    'price': '$75', 
                    'coverage': 'medium', 
                    'undertone': 'various', 
                    'best_for': 'anti_aging',
                    'where_to_buy': ['Sephora', 'Nordstrom', 'LaMer.com'],
                    'rating': '4.1/5',
                    'key_features': ['Anti-aging benefits', 'Miracle Broth', 'Luxury skincare']
                }
            ]
        }
        
        # Analyze each region and provide targeted recommendations
        for region_name, region_data in regional_analysis.items():
            print(f"DEBUG: Processing region {region_name}")
            quality_score = region_data.get('quality_score', 50)
            contrast_level = region_data.get('contrast_level', 'moderate')
            uniformity_score = region_data.get('uniformity_score', 50)
            
            region_recommendations = []
            
            # Select appropriate concealer category based on region analysis AND budget preferences
            if quality_score < 40 or contrast_level == 'very_high':
                # High coverage needed
                suitable_products = (concealer_products['heavy_duty'] + 
                                   concealer_products['color_correcting'] + 
                                   concealer_products['budget_friendly'])  # Include budget options
                coverage_need = 'Full coverage recommended'
                technique = 'Apply in thin layers, building coverage gradually. Use patting motions to blend.'
                priority_level = 'high'
            elif quality_score < 60 or contrast_level == 'high':
                # Medium to full coverage
                suitable_products = (concealer_products['color_correcting'] + 
                                   concealer_products['budget_friendly'])
                coverage_need = 'Medium to full coverage'
                technique = 'Use a small concealer brush or beauty sponge for precise application.'
                priority_level = 'medium'
            else:
                # Light coverage for maintenance
                suitable_products = (concealer_products['light_coverage'] + 
                                   concealer_products['budget_friendly'] + 
                                   concealer_products['luxury'])  # Include luxury for good skin
                coverage_need = 'Light coverage for enhancement'
                technique = 'Apply with fingertips or a damp beauty sponge for natural blending.'
                priority_level = 'low'
            
            # Match to skin tone and filter products
            skin_category = skin_tone_data.get('category', 'medium')
            skin_undertone = skin_tone_data.get('undertone_name', 'neutral')
            print(f"DEBUG: Skin category: {skin_category}, undertone: {skin_undertone}")
            
            # Filter products by undertone compatibility
            compatible_products = []
            for product in suitable_products:
                if product['undertone'] == 'various' or product['undertone'] == skin_undertone:
                    compatible_products.append(product)
            
            if not compatible_products:
                compatible_products = suitable_products  # Fallback to all if no matches
            
            # Sort by rating and provide multiple options
            compatible_products.sort(key=lambda x: float(x.get('rating', '4.0').split('/')[0]), reverse=True)
            
            # Select top 2-3 products for variety (budget, mid-range, high-end)
            selected_products = compatible_products[:3] if len(compatible_products) >= 3 else compatible_products
            
            for product in selected_products:
                print(f"DEBUG: Selected product for {region_name}: {product['brand']} {product['product']} - ${product['price']}")
                
                region_recommendations.append({
                    'product': product,
                    'coverage_need': coverage_need,
                    'application_technique': technique,
                    'priority': priority_level,
                    'shade_guidance': f"Choose a shade matching your {skin_category} {skin_undertone} undertone",
                'specific_concern': f"Address {contrast_level} contrast variations in {region_name.replace('_', ' ')}"
            })
            
            recommendations[region_name] = {
                'products': region_recommendations,
                'region_priority': 'high' if quality_score < 50 else 'medium' if quality_score < 70 else 'low',
                'estimated_improvement': f"Expected {min(30, (100 - quality_score) * 0.6):.0f}% improvement in uniformity"
            }
        
        print(f"DEBUG: Created {len(recommendations)} regional recommendations")
        
        # Overall skin tone matched concealer recommendation
        try:
            shade_recommendations = get_shade_recommendations(skin_tone_data)
            print(f"DEBUG: Got shade recommendations: {shade_recommendations}")
        except Exception as shade_error:
            print(f"DEBUG: Error getting shade recommendations: {shade_error}")
            shade_recommendations = ["Consult beauty advisor for perfect match"]
            
        general_recommendation = {
            'primary_concealer': {
                'skin_match': f"{skin_tone_data.get('category', 'medium').title()} tone with {skin_tone_data.get('undertone_name', 'neutral')} undertone",
                'recommended_shades': shade_recommendations,
                'application_order': [
                    "1. Apply color corrector if needed (orange/peach for dark spots)",
                    "2. Apply skin-matched concealer over corrector",
                    "3. Set with translucent powder",
                    "4. Blend edges seamlessly into surrounding skin"
                ]
            },
            'tools_needed': [
                "Small concealer brush for precision",
                "Damp beauty sponge for blending", 
                "Setting powder",
                "Color corrector (optional, for severe contrasts)"
            ]
        }
        
        result = {
            'regional_recommendations': recommendations,
            'general_guidance': general_recommendation,
            'skin_analysis_summary': {
                'tone': skin_tone_data.get('category', 'medium'),
                'undertone': skin_tone_data.get('undertone_name', 'neutral'),
                'overall_quality': regional_analysis and np.mean([r['quality_score'] for r in regional_analysis.values()]) or 50
            }
        }
        
        print(f"DEBUG: Final concealer result structure: {list(result.keys())}")
        print(f"DEBUG: Regional recommendations count: {len(result['regional_recommendations'])}")
        return result
        
    except Exception as e:
        print(f"ERROR in get_contrast_based_concealer_recommendations: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            'regional_recommendations': {},
            'general_guidance': {'error': str(e)},
            'skin_analysis_summary': {}
        }

def get_shade_recommendations(skin_tone_data):
    """Get specific concealer shade recommendations based on skin analysis"""
    category = skin_tone_data.get('category', 'medium')
    undertone = skin_tone_data.get('undertone_name', 'neutral')
    
    shade_db = {
        'fair': {
            'cool': ['NARS Chantilly', 'Urban Decay Fair Cool', 'Tarte Fair Light Neutral'],
            'warm': ['NARS Vanilla', 'Urban Decay Fair Warm', 'Tarte Fair Light Sand'],
            'neutral': ['Fenty 120', 'Rare Beauty 110N', 'Glossier G11']
        },
        'light': {
            'cool': ['NARS Custard', 'Urban Decay Light Cool', 'Tarte Light Neutral'],
            'warm': ['NARS Ginger', 'Urban Decay Light Warm', 'Tarte Light Sand'],
            'neutral': ['Fenty 150', 'Rare Beauty 140N', 'Glossier G12']
        },
        'medium': {
            'cool': ['NARS Amande', 'Urban Decay Medium Cool', 'Tarte Medium Neutral'],
            'warm': ['NARS Hazelnut', 'Urban Decay Medium Warm', 'Tarte Medium Sand'],
            'neutral': ['Fenty 220', 'Rare Beauty 200N', 'Glossier G6']
        },
        'dark': {
            'cool': ['NARS Dark Coffee', 'Urban Decay Deep Cool', 'Tarte Deep Neutral'],
            'warm': ['NARS Dark Ginger', 'Urban Decay Deep Warm', 'Tarte Deep Sand'],
            'neutral': ['Fenty 350', 'Rare Beauty 330N', 'Glossier G9']
        }
    }
    
    return shade_db.get(category, {}).get(undertone, ['Consult beauty advisor for perfect match'])

def get_tone_matching_concealer(spot_area_color, surrounding_area_color, facial_zones):
    """Get concealer recommendation to seamlessly blend spot with surrounding area"""
    
    # Calculate the ideal concealer tone to bridge spot and surrounding area
    spot_r, spot_g, spot_b = spot_area_color
    surr_r, surr_g, surr_b = surrounding_area_color
    
    # Blend ratio: 70% surrounding tone + 30% lifting from dark spot
    ideal_r = int(surr_r * 0.7 + spot_r * 0.3 + 15)  # Slight brightening
    ideal_g = int(surr_g * 0.7 + spot_g * 0.3 + 10)
    ideal_b = int(surr_b * 0.7 + spot_b * 0.3 + 5)
    
    # Clamp values to valid RGB range
    ideal_r = max(0, min(255, ideal_r))
    ideal_g = max(0, min(255, ideal_g))
    ideal_b = max(0, min(255, ideal_b))
    
    ideal_hex = f'#{ideal_r:02x}{ideal_g:02x}{ideal_b:02x}'
    
    # Enhanced concealer database with tone-matching algorithm
    concealer_database = [
        # Fair tones
        {'brand': 'NARS', 'shade': 'Chantilly', 'hex': '#F5DEB3', 'undertone': 'neutral', 'coverage': 'full'},
        {'brand': 'Tarte', 'shade': 'Fair Ivory', 'hex': '#F2E4C1', 'undertone': 'warm', 'coverage': 'medium'},
        {'brand': 'Urban Decay', 'shade': 'Fair Warm', 'hex': '#F0D5A8', 'undertone': 'warm', 'coverage': 'full'},
        
        # Light tones
        {'brand': 'NARS', 'shade': 'Vanilla', 'hex': '#E6C2A6', 'undertone': 'neutral', 'coverage': 'full'},
        {'brand': 'Tarte', 'shade': 'Light Neutral', 'hex': '#DDB892', 'undertone': 'neutral', 'coverage': 'medium'},
        {'brand': 'Fenty Beauty', 'shade': '130', 'hex': '#E8C5A0', 'undertone': 'warm', 'coverage': 'full'},
        
        # Medium tones  
        {'brand': 'Fenty Beauty', 'shade': '220', 'hex': '#D4A574', 'undertone': 'warm', 'coverage': 'full'},
        {'brand': 'NARS', 'shade': 'Custard', 'hex': '#C8956D', 'undertone': 'yellow', 'coverage': 'full'},
        {'brand': 'Tarte', 'shade': 'Medium Honey', 'hex': '#C89664', 'undertone': 'warm', 'coverage': 'medium'},
        
        # Deep tones
        {'brand': 'Fenty Beauty', 'shade': '350', 'hex': '#A67C52', 'undertone': 'warm', 'coverage': 'full'},
        {'brand': 'NARS', 'shade': 'Amande', 'hex': '#9D6B47', 'undertone': 'neutral', 'coverage': 'full'},
        {'brand': 'Tarte', 'shade': 'Deep Honey', 'hex': '#8B5A3C', 'undertone': 'warm', 'coverage': 'medium'}
    ]
    
    # Find best matching concealer
    def color_distance(hex1, hex2):
        r1, g1, b1 = int(hex1[1:3], 16), int(hex1[3:5], 16), int(hex1[5:7], 16)
        r2, g2, b2 = int(hex2[1:3], 16), int(hex2[3:5], 16), int(hex2[5:7], 16)
        return ((r2-r1)**2 + (g2-g1)**2 + (b2-b1)**2)**0.5
    
    best_match = min(concealer_database, key=lambda c: color_distance(ideal_hex, c['hex']))
    
    # Application techniques based on facial zones
    zone_techniques = {
        'forehead': 'Apply in light layers, blend downward',
        'cheeks': 'Pat gently, blend in circular motions',
        'nose': 'Use small brush, blend carefully around curves',
        'chin': 'Apply with fingertip, blend upward'
    }
    
    # Determine primary zone for technique recommendation
    primary_zone = facial_zones[0] if facial_zones else 'cheeks'
    technique = zone_techniques.get(primary_zone, 'Pat and blend gently')
    
    return {
        'ideal_tone': {
            'rgb': [ideal_r, ideal_g, ideal_b],
            'hex': ideal_hex
        },
        'recommended_concealer': best_match,
        'blending_strategy': f'{technique} - Use {best_match["coverage"]} coverage for best results',
        'color_match_confidence': 95 - int(color_distance(ideal_hex, best_match['hex']))
    }

def get_simple_concealer_recommendation(skin_tone_data, coverage_type='medium'):
    """Simplified concealer recommendation based on average skin tone"""
    
    # Default skin tone if no data
    if not skin_tone_data or not skin_tone_data.get('rgb'):
        skin_rgb = [200, 170, 140]  # Default medium tone
    else:
        skin_rgb = skin_tone_data['rgb']
    
    # Adjust for concealer tone (slightly lighter than skin)
    concealer_r = min(255, skin_rgb[0] + 10)
    concealer_g = min(255, skin_rgb[1] + 8)  
    concealer_b = min(255, skin_rgb[2] + 5)
    
    concealer_hex = f'#{concealer_r:02x}{concealer_g:02x}{concealer_b:02x}'
    
    # Simplified concealer database
    concealer_options = {
        'primary': {'brand': 'NARS', 'product': 'Radiant Creamy Concealer', 'shade': 'Custom Match', 'hex': concealer_hex, 'reason': 'Perfect tone match for your skin'},
        'high_coverage': {'brand': 'Tarte', 'product': 'Shape Tape', 'shade': 'Custom Match', 'hex': concealer_hex, 'reason': 'Full coverage for stubborn spots'},
        'medium_coverage': {'brand': 'Fenty Beauty', 'product': 'Pro Filt\'r Concealer', 'shade': 'Custom Match', 'hex': concealer_hex, 'reason': 'Buildable coverage, natural finish'},
        'light_coverage': {'brand': 'Glossier', 'product': 'Stretch Concealer', 'shade': 'Custom Match', 'hex': concealer_hex, 'reason': 'Light coverage, skin-like finish'}
    }
    
    return concealer_options.get(coverage_type, concealer_options['primary'])
    ideal_g = int(surr_g * 0.7 + spot_g * 0.3 + 15)
    ideal_b = int(surr_b * 0.7 + spot_b * 0.3 + 15)
    
    # Ensure values don't exceed 255
    ideal_r = min(255, ideal_r)
    ideal_g = min(255, ideal_g)
    ideal_b = min(255, ideal_b)
    
    ideal_hex = f"#{ideal_r:02x}{ideal_g:02x}{ideal_b:02x}"
    ideal_luminance = (ideal_r + ideal_g + ideal_b) / 3
    
    # Determine tone category and undertone
    if ideal_luminance > 200:
        tone_category = 'light'
    elif ideal_luminance > 150:
        tone_category = 'medium'
    else:
        tone_category = 'dark'
    
    red_yellow_ratio = (ideal_r + ideal_g) / (ideal_b + 1)
    if red_yellow_ratio > 1.8:
        undertone = 'undertone_warm'
    elif red_yellow_ratio < 1.4:
        undertone = 'undertone_cool'
    else:
        undertone = 'undertone_neutral'
    
    # Get the closest matching concealer
    if tone_category in CONCEALER_DATABASE and undertone in CONCEALER_DATABASE[tone_category]:
        concealers = CONCEALER_DATABASE[tone_category][undertone]
        # Find the closest match by hex color
        best_match = min(concealers, key=lambda c: color_distance(c['hex'], ideal_hex))
        
        return {
            'ideal_tone': {
                'rgb': [ideal_r, ideal_g, ideal_b],
                'hex': ideal_hex,
                'luminance': ideal_luminance
            },
            'recommended_concealer': best_match,
            'blending_strategy': get_blending_strategy(spot_area_color, surrounding_area_color)
        }
    
    # Fallback
    return {
        'ideal_tone': {'rgb': [ideal_r, ideal_g, ideal_b], 'hex': ideal_hex},
        'recommended_concealer': CONCEALER_DATABASE['medium']['undertone_neutral'][0],
        'blending_strategy': 'Apply concealer in thin layers, blending outward to match surrounding skin.'
    }

def color_distance(hex1, hex2):
    """Calculate color distance between two hex colors"""
    try:
        r1, g1, b1 = int(hex1[1:3], 16), int(hex1[3:5], 16), int(hex1[5:7], 16)
        r2, g2, b2 = int(hex2[1:3], 16), int(hex2[3:5], 16), int(hex2[5:7], 16)
        return ((r1-r2)**2 + (g1-g2)**2 + (b1-b2)**2)**0.5
    except:
        return float('inf')

def get_blending_strategy(spot_color, surrounding_color):
    """Get specific blending strategy based on color difference"""
    spot_lum = sum(spot_color) / 3
    surr_lum = sum(surrounding_color) / 3
    contrast_diff = surr_lum - spot_lum
    
    if contrast_diff > 40:
        return "High contrast spot: Apply concealer in center, blend outward with stippling motion. Use setting powder."
    elif contrast_diff > 20:
        return "Medium contrast: Dab concealer, blend edges with fingertip using patting motion."
    else:
        return "Low contrast: Light application with brush, blend seamlessly with surrounding skin."

def get_application_tip(spot_area):
    """Get application tip based on spot size"""
    if spot_area < 100:
        return "Use a small brush or fingertip to dab concealer precisely on this tiny spot."
    elif spot_area < 300:
        return "Apply concealer with a small brush, blend edges gently with fingertip."
    else:
        return "Use a concealer brush to cover area, blend outward with makeup sponge."

@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/api/assistant', methods=['POST'])
def assistant():
    data = request.get_json() or {}
    command = (data.get('command') or '').lower()
    if not command:
        return jsonify({'response': "I'm listening. Try saying: 'hello', 'time', 'analyze face', or 'glamshade status'."})
    if 'hello' in command or 'hi' in command:
        return jsonify({'response': 'Hello! I am Glamshade, your smart mirror assistant.'})
    if 'time' in command:
        return jsonify({'response': 'The current time is ' + datetime.now().strftime('%H:%M:%S')})
    if 'analyze' in command or 'face' in command or 'spots' in command or 'marks' in command:
        return jsonify({'response': 'Face analysis mode activated! Click "Analyze Face" button to detect dark spots and marks.', 'action': 'analyze_face'})
    if 'status' in command or 'glamshade' in command or 'mirror' in command:
        return jsonify({'response': 'Glamshade is active. Camera feed is mirrored in the UI.'})
    return jsonify({'response': "I heard: " + command})

@app.route('/api/analyze_face_realtime', methods=['POST'])
def analyze_face_realtime():
    print("=" * 50)
    print("🔍 REAL-TIME CONTRAST ANALYSIS ENDPOINT CALLED")
    print("=" * 50)
    
    try:
        data = request.get_json()
        print(f"📥 Received data: {type(data)}")
        
        image_data = data.get('image')
        if not image_data:
            print("❌ ERROR: No image data provided")
            return jsonify({'error': 'No image data provided'})

        # Check if image data has proper data URL format
        if ',' not in image_data:
            print("❌ ERROR: Invalid image data format - missing data URL prefix")
            return jsonify({'error': 'Invalid image data format'})

        # Remove data URL prefix
        image_data = image_data.split(',')[1]
        print(f"📸 Processing image data: {len(image_data)} characters")
        
        if len(image_data) == 0:
            print("❌ ERROR: Empty image data after removing prefix")
            return jsonify({'error': 'Empty image data'})

        # Decode base64 image
        try:
            image_bytes = base64.b64decode(image_data)
            if len(image_bytes) == 0:
                print("❌ ERROR: Empty image bytes after base64 decode")
                return jsonify({'error': 'Failed to decode image data'})
                
            image = Image.open(BytesIO(image_bytes))
            image_array = np.array(image)
            print(f"🖼️ Image dimensions: {image_array.shape}")
        except Exception as img_error:
            print(f"❌ ERROR decoding image: {str(img_error)}")
            return jsonify({'error': f'Failed to process image: {str(img_error)}'})

        # Convert RGB to BGR for OpenCV
        image_bgr = cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)

        # Detect face using Haar cascade
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(image_bgr, 1.1, 4)
        print(f"👤 Detected faces: {len(faces)}")

        if len(faces) == 0:
            return jsonify({'faces': [], 'contrast_analysis': {}, 'message': 'No face detected'})

        # Process the first detected face
        (x, y, w, h) = faces[0]
        face_roi = image_bgr[y:y+h, x:x+w]

        # NEW APPROACH: Real-time contrast analysis instead of spot counting
        print("🔬 Performing real-time contrast analysis...")
        contrast_analysis = analyze_facial_contrast_variations(face_roi)
        print(f"📊 Analyzed {contrast_analysis['overall_metrics']['total_regions_analyzed']} regions")
        
        # Analyze skin tone for comprehensive data
        skin_tone_analysis = analyze_skin_tone(face_roi)

        # Store real-time data
        global latest_realtime_data
        
        # Initialize or update session data
        if not latest_realtime_data:
            latest_realtime_data = {
                'contrast_analysis': {},
                'face': None,
                'skin_tone': {},
                'timestamp': None,
                'multi_angle_analysis': [],
                'face_positions': [],
                'session_frames': 0,
                'quality_history': []
            }

        # Update session counter
        latest_realtime_data['session_frames'] = latest_realtime_data.get('session_frames', 0) + 1

        # Store current frame data with contrast analysis
        latest_realtime_data.update({
            'contrast_analysis': contrast_analysis,
            'face': {'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h)},
            'skin_tone': skin_tone_analysis,
            'timestamp': datetime.now().isoformat()
        })

        # Add to multi-angle collection
        current_frame_data = {
            'contrast_analysis': contrast_analysis,
            'skin_tone': skin_tone_analysis,
            'face_position': {'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h)},
            'timestamp': datetime.now().isoformat(),
            'frame_number': latest_realtime_data['session_frames'],
            'overall_quality': contrast_analysis['overall_metrics']['overall_skin_quality']
        }

        # Ensure arrays exist
        if 'multi_angle_analysis' not in latest_realtime_data:
            latest_realtime_data['multi_angle_analysis'] = []
        if 'face_positions' not in latest_realtime_data:
            latest_realtime_data['face_positions'] = []
        if 'quality_history' not in latest_realtime_data:
            latest_realtime_data['quality_history'] = []
            
        latest_realtime_data['multi_angle_analysis'].append(current_frame_data)
        latest_realtime_data['face_positions'].append(current_frame_data['face_position'])
        latest_realtime_data['quality_history'].append(current_frame_data['overall_quality'])

        print(f"💾 Stored frame {latest_realtime_data['session_frames']} with quality score: {current_frame_data['overall_quality']:.1f}")
        
        # Generate real-time insights
        regional_quality = {}
        for region_name, region_data in contrast_analysis['regional_analysis'].items():
            quality_score = region_data['quality_score']
            if quality_score >= 80:
                status = "excellent"
            elif quality_score >= 60:
                status = "good"
            elif quality_score >= 40:
                status = "moderate"  
            else:
                status = "needs_attention"
                
            regional_quality[region_name] = {
                'status': status,
                'score': quality_score,
                'uniformity': region_data['uniformity_score'],
                'smoothness': region_data['smoothness_score']
            }

        response_data = {
            'analysis_type': 'realtime_contrast',
            'faces': [{'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h)}],
            'contrast_analysis': contrast_analysis,
            'regional_quality': regional_quality,
            'skin_tone': skin_tone_analysis,
            'session_info': {
                'frame_number': latest_realtime_data['session_frames'],
                'timestamp': latest_realtime_data['timestamp']
            },
            'message': f'Real-time contrast analysis completed. Overall skin quality: {contrast_analysis["overall_metrics"]["overall_skin_quality"]:.1f}/100'
        }

        print(f"✅ Real-time analysis complete - Quality: {contrast_analysis['overall_metrics']['overall_skin_quality']:.1f}/100")
        return jsonify(response_data)

    except Exception as e:
        print(f"❌ ERROR in analyze_face_realtime: {str(e)}")
        return jsonify({'error': f'Real-time analysis failed: {str(e)}'})


@app.route('/api/analyze_face', methods=['POST'])
def analyze_face():
    try:
        data = request.get_json()
        image_data = data.get('image')
        if not image_data:
            return jsonify({'error': 'No image data provided'})

        # Remove data URL prefix
        image_data = image_data.split(',')[1]

        # Decode base64 image
        image_bytes = base64.b64decode(image_data)
        image = Image.open(BytesIO(image_bytes))
        image_array = np.array(image)

        # Convert RGB to BGR for OpenCV
        image_bgr = cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)

        # Detect face using Haar cascade
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(image_bgr, 1.1, 4)

        if len(faces) == 0:
            return jsonify({'error': 'No face detected in the image'})

        # Process the first detected face
        (x, y, w, h) = faces[0]
        face_roi = image_bgr[y:y+h, x:x+w]

        # NEW APPROACH: Analyze contrast variations instead of counting spots
        print("DEBUG: Starting contrast analysis instead of spot counting...")
        contrast_analysis = analyze_facial_contrast_variations(face_roi)
        print(f"DEBUG: Contrast analysis completed for {contrast_analysis['overall_metrics']['total_regions_analyzed']} regions")
        
        # Traditional skin tone analysis (still useful for recommendations)
        skin_tone_data = analyze_skin_tone(face_roi)
        facial_zones = analyze_facial_zones(face_roi)
        
        # Enhanced response with user-friendly insights
        regional_insights = []
        for region_name, region_data in contrast_analysis['regional_analysis'].items():
            # Get user-friendly region info
            region_info = get_user_friendly_region_analysis(region_name, region_data)
            regional_insights.append(region_info)
        
        # Generate overall skin assessment
        overall_quality = contrast_analysis['overall_metrics']['overall_skin_quality']
        if overall_quality >= 80:
            overall_assessment = "Your skin shows excellent uniformity across all analyzed regions."
        elif overall_quality >= 60:
            overall_assessment = "Your skin shows good overall condition with minor variations."
        elif overall_quality >= 40:
            overall_assessment = "Your skin shows moderate uniformity with some areas needing attention."
        else:
            overall_assessment = "Your skin shows significant variations that may benefit from targeted treatment."

        # Generate concealer recommendations based on contrast analysis
        print("DEBUG: Generating concealer recommendations...")
        print(f"DEBUG: Regional analysis keys: {list(contrast_analysis['regional_analysis'].keys())}")
        print(f"DEBUG: Skin tone data: {skin_tone_data}")
        concealer_recommendations = get_contrast_based_concealer_recommendations(
            contrast_analysis['regional_analysis'], 
            skin_tone_data, 
            facial_zones
        )
        print(f"DEBUG: Generated recommendations structure: {list(concealer_recommendations.keys())}")
        print(f"DEBUG: Regional recommendations: {len(concealer_recommendations.get('regional_recommendations', {}))}")
        if concealer_recommendations.get('regional_recommendations'):
            print(f"DEBUG: First regional recommendation: {list(concealer_recommendations['regional_recommendations'].items())[0] if concealer_recommendations['regional_recommendations'] else 'None'}")

        return jsonify({
            'analysis_type': 'contrast_based',
            'face': {'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h)},
            'skin_tone': skin_tone_data,
            'facial_zones': facial_zones,
            'contrast_analysis': contrast_analysis,
            'regional_insights': regional_insights,
            'overall_assessment': overall_assessment,
            'concealer_recommendations': concealer_recommendations,
            'recommendations': {
                'most_uniform_region': contrast_analysis['overall_metrics']['most_uniform_region'],
                'needs_most_attention': contrast_analysis['overall_metrics']['max_contrast_region'],
                'overall_skin_quality': overall_quality
            },
            'message': f'Completed contrast analysis of {len(regional_insights)} facial regions. Overall skin quality: {overall_quality:.1f}/100'
        })
    except Exception as e:
        print(f"ERROR in analyze_face: {str(e)}")
        return jsonify({'error': f'Analysis failed: {str(e)}'})

@app.route('/api/start_multi_angle_capture', methods=['POST'])
def start_multi_angle_capture():
    """Initialize guided multi-angle capture session"""
    global latest_realtime_data
    
    try:
        # Initialize multi-angle capture session
        latest_realtime_data = {
            'multi_angle_session': {
                'active': True,
                'current_angle': 'front',
                'completed_angles': [],
                'angle_sequence': ['front', 'right', 'left', 'up', 'down'],
                'angle_data': {},
                'session_start': datetime.now().isoformat()
            },
            'contrast_analysis': {},
            'face': None,
            'skin_tone': {},
            'timestamp': None,
            'session_frames': 0
        }
        
        return jsonify({
            'success': True,
            'message': 'Multi-angle capture session started',
            'current_angle': 'front',
            'angle_instructions': get_angle_instructions('front'),
            'progress': '0/5 angles captured'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

def get_angle_instructions(angle):
    """Get specific instructions for each face angle"""
    instructions = {
        'front': {
            'title': 'Front Face Position',
            'instruction': '📱 Look directly at the camera. Keep your face centered and well-lit.',
            'tips': ['Face the camera straight on', 'Keep your chin level', 'Ensure good lighting on your face'],
            'duration': 3
        },
        'right': {
            'title': 'Right Profile',
            'instruction': '➡️ Turn your head to the RIGHT (your right side facing camera).',
            'tips': ['Show your right cheek and temple area', 'Keep your head steady', 'Maintain the same distance from camera'],
            'duration': 3
        },
        'left': {
            'title': 'Left Profile', 
            'instruction': '⬅️ Turn your head to the LEFT (your left side facing camera).',
            'tips': ['Show your left cheek and temple area', 'Keep your head steady', 'Maintain the same distance from camera'],
            'duration': 3
        },
        'up': {
            'title': 'Upward Angle',
            'instruction': '⬆️ Tilt your head UP slightly to show your chin and jaw area.',
            'tips': ['Lift your chin to show jawline', 'Keep eyes looking at camera', 'Show underside of chin clearly'],
            'duration': 3
        },
        'down': {
            'title': 'Downward Angle',
            'instruction': '⬇️ Tilt your head DOWN slightly to show your forehead area.',
            'tips': ['Lower your chin to emphasize forehead', 'Keep forehead well-lit', 'Show temple and upper face areas'],
            'duration': 3
        }
    }
    return instructions.get(angle, instructions['front'])

@app.route('/api/capture_angle', methods=['POST'])
def capture_angle():
    """Capture and analyze a specific angle"""
    global latest_realtime_data
    
    try:
        data = request.get_json()
        image_data = data.get('image')
        if not image_data:
            return jsonify({'error': 'No image data provided'})

        # Check if multi-angle session is active
        if not latest_realtime_data or not latest_realtime_data.get('multi_angle_session', {}).get('active'):
            return jsonify({'error': 'Multi-angle capture session not active. Start session first.'})

        session = latest_realtime_data['multi_angle_session']
        current_angle = session['current_angle']
        
        print(f"🔍 Capturing {current_angle} angle...")

        # Process the image
        image_data = image_data.split(',')[1]
        image_bytes = base64.b64decode(image_data)
        image = Image.open(BytesIO(image_bytes))
        image_array = np.array(image)
        image_bgr = cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)

        # Detect face
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(image_bgr, 1.1, 4)

        if len(faces) == 0:
            return jsonify({
                'error': f'No face detected in {current_angle} angle. Please adjust position and try again.',
                'current_angle': current_angle,
                'retry': True
            })

        # Process face and analyze
        (x, y, w, h) = faces[0]
        face_roi = image_bgr[y:y+h, x:x+w]
        
        # Perform contrast analysis for this angle
        contrast_analysis = analyze_facial_contrast_variations(face_roi)
        skin_tone_data = analyze_skin_tone(face_roi)
        facial_zones = analyze_facial_zones(face_roi)

        # Store angle data
        angle_data = {
            'angle': current_angle,
            'face_position': {'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h)},
            'contrast_analysis': contrast_analysis,
            'skin_tone': skin_tone_data,
            'facial_zones': facial_zones,
            'timestamp': datetime.now().isoformat(),
            'quality_score': contrast_analysis['overall_metrics']['overall_skin_quality']
        }

        # Save to session
        session['angle_data'][current_angle] = angle_data
        session['completed_angles'].append(current_angle)
        
        # Determine next angle
        angle_sequence = session['angle_sequence']
        current_index = angle_sequence.index(current_angle)
        
        if current_index + 1 < len(angle_sequence):
            next_angle = angle_sequence[current_index + 1]
            session['current_angle'] = next_angle
            completed_count = len(session['completed_angles'])
            
            response = {
                'success': True,
                'angle_captured': current_angle,
                'quality_score': angle_data['quality_score'],
                'next_angle': next_angle,
                'angle_instructions': get_angle_instructions(next_angle),
                'progress': f'{completed_count}/5 angles captured',
                'completed': False
            }
        else:
            # All angles completed
            session['active'] = False
            session['completed_at'] = datetime.now().isoformat()
            
            # Generate aggregated analysis
            aggregated_analysis = aggregate_multi_angle_contrast_analysis(session['angle_data'])
            
            response = {
                'success': True,
                'angle_captured': current_angle,
                'quality_score': angle_data['quality_score'],
                'progress': '5/5 angles captured',
                'completed': True,
                'aggregated_analysis': aggregated_analysis,
                'message': 'Multi-angle analysis complete! View your comprehensive skin quality report.'
            }

        print(f"✅ {current_angle} angle captured. Quality: {angle_data['quality_score']:.1f}")
        return jsonify(response)

    except Exception as e:
        print(f"❌ Error capturing angle: {str(e)}")
        return jsonify({'error': f'Angle capture failed: {str(e)}'})

def aggregate_multi_angle_contrast_analysis(angle_data):
    """Aggregate contrast analysis from multiple angles into comprehensive report"""
    try:
        if not angle_data:
            return {'error': 'No angle data available'}

        angles_analyzed = list(angle_data.keys())
        regional_aggregation = {}
        overall_scores = []
        
        # Aggregate by region across all angles
        all_regions = set()
        for angle_info in angle_data.values():
            if 'contrast_analysis' in angle_info and 'regional_analysis' in angle_info['contrast_analysis']:
                all_regions.update(angle_info['contrast_analysis']['regional_analysis'].keys())
        
        for region in all_regions:
            region_scores = []
            region_data_by_angle = {}
            
            for angle, angle_info in angle_data.items():
                regional_analysis = angle_info.get('contrast_analysis', {}).get('regional_analysis', {})
                if region in regional_analysis:
                    region_data = regional_analysis[region]
                    region_scores.append(region_data['quality_score'])
                    region_data_by_angle[angle] = {
                        'quality_score': region_data['quality_score'],
                        'uniformity_score': region_data['uniformity_score'],
                        'smoothness_score': region_data['smoothness_score'],
                        'contrast_level': region_data['contrast_level']
                    }
            
            if region_scores:
                regional_aggregation[region] = {
                    'average_quality': float(np.mean(region_scores)),
                    'quality_range': float(np.max(region_scores) - np.min(region_scores)),
                    'best_angle': max(region_data_by_angle.keys(), 
                                    key=lambda a: region_data_by_angle[a]['quality_score']),
                    'worst_angle': min(region_data_by_angle.keys(),
                                     key=lambda a: region_data_by_angle[a]['quality_score']),
                    'angle_variations': region_data_by_angle,
                    'consistency_score': max(0, 100 - (np.std(region_scores) * 3))  # Lower std = higher consistency
                }
        
        # Calculate overall statistics
        for angle_info in angle_data.values():
            if 'quality_score' in angle_info:
                overall_scores.append(angle_info['quality_score'])
        
        # Best and worst angles overall
        best_angle = max(angle_data.keys(), key=lambda a: angle_data[a].get('quality_score', 0))
        worst_angle = min(angle_data.keys(), key=lambda a: angle_data[a].get('quality_score', 0))
        
        # Generate comprehensive insights
        insights = []
        for region, data in regional_aggregation.items():
            if data['quality_range'] > 20:
                insights.append(f"{region.replace('_', ' ').title()}: Significant variation across angles (range: {data['quality_range']:.0f} points)")
            if data['average_quality'] < 50:
                insights.append(f"{region.replace('_', ' ').title()}: Consistently needs attention across all angles")
            if data['consistency_score'] > 80:
                insights.append(f"{region.replace('_', ' ').title()}: Very consistent quality across angles")
        
        return {
            'angles_analyzed': angles_analyzed,
            'total_angles': len(angles_analyzed),
            'regional_aggregation': regional_aggregation,
            'overall_statistics': {
                'average_quality': float(np.mean(overall_scores)) if overall_scores else 0,
                'quality_range': float(np.max(overall_scores) - np.min(overall_scores)) if overall_scores else 0,
                'best_angle': best_angle,
                'worst_angle': worst_angle,
                'best_angle_score': float(angle_data[best_angle].get('quality_score', 0)),
                'worst_angle_score': float(angle_data[worst_angle].get('quality_score', 0))
            },
            'comprehensive_insights': insights,
            'analysis_timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        return {'error': f'Aggregation failed: {str(e)}'}

@app.route('/api/get_multi_angle_results', methods=['GET'])
def get_multi_angle_results():
    """Get the complete multi-angle analysis results"""
    global latest_realtime_data
    
    try:
        if not latest_realtime_data or 'multi_angle_session' not in latest_realtime_data:
            return jsonify({'error': 'No multi-angle session found'})
        
        session = latest_realtime_data['multi_angle_session']
        
        if not session.get('angle_data'):
            return jsonify({'error': 'No angle data captured yet'})
        
        # Generate or retrieve aggregated analysis
        if len(session['completed_angles']) == 5:
            aggregated_analysis = aggregate_multi_angle_contrast_analysis(session['angle_data'])
            
            # Generate concealer recommendations based on multi-angle data
            combined_regional_analysis = {}
            combined_skin_tone = {}
            
            # Combine data from all angles for comprehensive concealer recommendations
            for angle, data in session['angle_data'].items():
                if 'contrast_analysis' in data:
                    regional_analysis = data['contrast_analysis'].get('regional_analysis', {})
                    for region, region_data in regional_analysis.items():
                        if region not in combined_regional_analysis:
                            combined_regional_analysis[region] = []
                        combined_regional_analysis[region].append(region_data)
                
                if 'skin_tone' in data and not combined_skin_tone:
                    combined_skin_tone = data['skin_tone']  # Use skin tone from first successful analysis
            
            # Average the regional analysis
            averaged_regional_analysis = {}
            for region, data_list in combined_regional_analysis.items():
                averaged_regional_analysis[region] = {
                    'quality_score': np.mean([d['quality_score'] for d in data_list]),
                    'uniformity_score': np.mean([d['uniformity_score'] for d in data_list]),
                    'smoothness_score': np.mean([d['smoothness_score'] for d in data_list]),
                    'contrast_level': max(set([d['contrast_level'] for d in data_list]), 
                                        key=[d['contrast_level'] for d in data_list].count)  # Most common level
                }
            
            concealer_recommendations = get_contrast_based_concealer_recommendations(
                averaged_regional_analysis, 
                combined_skin_tone, 
                {}
            )
            
            return jsonify({
                'session_complete': True,
                'angles_captured': session['completed_angles'],
                'aggregated_analysis': aggregated_analysis,
                'concealer_recommendations': concealer_recommendations,
                'session_summary': {
                    'start_time': session['session_start'],
                    'completion_time': session.get('completed_at'),
                    'total_angles': len(session['completed_angles'])
                }
            })
        else:
            return jsonify({
                'session_complete': False,
                'angles_captured': session['completed_angles'],
                'current_angle': session.get('current_angle'),
                'progress': f"{len(session['completed_angles'])}/5 angles captured"
            })
            
    except Exception as e:
        return jsonify({'error': f'Failed to get results: {str(e)}'})

@app.route('/api/get_realtime_concealer_recommendations', methods=['POST'])
def get_realtime_concealer_recommendations():
    try:
        global latest_realtime_data
        
        if not latest_realtime_data['spots']:
            return jsonify({'error': 'No real-time tracking data available. Please start tracking first.'})
        
        data = request.get_json()
        if not data or 'image' not in data:
            return jsonify({'error': 'No image data provided'})

        # Decode the base64 image for detailed analysis
        image_data = data['image'].split(',')[1]
        image_bytes = base64.b64decode(image_data)
        image = Image.open(BytesIO(image_bytes))
        image_array = np.array(image)
        image_bgr = cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)
        
        # Detect face
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(image_bgr, 1.1, 4)
        
        if len(faces) == 0:
            return jsonify({'error': 'No face detected for concealer analysis'})
        
        (x, y, w, h) = faces[0]
        face_roi = image_bgr[y:y+h, x:x+w]
        
        # Perform detailed analysis for concealer recommendations
        skin_tone_data = analyze_skin_tone(face_roi)
        facial_zones = analyze_facial_zones(face_roi)
        
        # Enhanced spot analysis with concealer recommendations using real-time data
        enhanced_spots = []
        for rt_spot in latest_realtime_data['spots']:
            # Convert real-time spot coordinates for detailed analysis
            spot_x_rel = rt_spot['x'] - x
            spot_y_rel = rt_spot['y'] - y
            spot_w = rt_spot['width']
            spot_h = rt_spot['height']
            
            # Get spot and surrounding colors for tone matching
            if (0 <= spot_x_rel < face_roi.shape[1] and 0 <= spot_y_rel < face_roi.shape[0]):
                spot_region = face_roi[max(0, spot_y_rel):min(face_roi.shape[0], spot_y_rel+spot_h), 
                                     max(0, spot_x_rel):min(face_roi.shape[1], spot_x_rel+spot_w)]
                
                if spot_region.size > 0:
                    spot_avg_color = [
                        int(np.mean(spot_region[:,:,2])),
                        int(np.mean(spot_region[:,:,1])),
                        int(np.mean(spot_region[:,:,0]))
                    ]
                    
                    # Surrounding area
                    padding = 25
                    surr_x1 = max(0, spot_x_rel - padding)
                    surr_y1 = max(0, spot_y_rel - padding)
                    surr_x2 = min(face_roi.shape[1], spot_x_rel + spot_w + padding)
                    surr_y2 = min(face_roi.shape[0], spot_y_rel + spot_h + padding)
                    
                    surr_region = face_roi[surr_y1:surr_y2, surr_x1:surr_x2]
                    surr_avg_color = [
                        int(np.mean(surr_region[:,:,2])),
                        int(np.mean(surr_region[:,:,1])),
                        int(np.mean(surr_region[:,:,0]))
                    ]
                    
                    # Get tone-matching concealer
                    tone_match = get_tone_matching_concealer(spot_avg_color, surr_avg_color, facial_zones)
                    
                    enhanced_spot = rt_spot.copy()
                    enhanced_spot['spot_color'] = spot_avg_color
                    enhanced_spot['surrounding_color'] = surr_avg_color
                    enhanced_spot['tone_matching_concealer'] = tone_match
                    enhanced_spot['application_tip'] = get_application_tip(rt_spot.get('area', 100))
                    enhanced_spots.append(enhanced_spot)
        
        return jsonify({
            'spots': enhanced_spots,
            'face': {'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h)},
            'skin_tone': skin_tone_data,
            'facial_zones': facial_zones,
            'realtime_session_info': {
                'total_spots_tracked': latest_realtime_data['total_spots_tracked'],
                'tracking_duration': latest_realtime_data['timestamp']
            },
            'message': f'Concealer recommendations based on {len(enhanced_spots)} tracked spots from real-time analysis.'
        })
        
    except Exception as e:
        return jsonify({'error': f'Concealer analysis failed: {str(e)}'})

@app.route('/api/start_realtime_tracking', methods=['POST'])
def start_realtime_tracking():
    """Initialize/reset real-time tracking session"""
    global latest_realtime_data
    
    try:
        # Reset session data for new tracking session
        latest_realtime_data = {
            'spots': [],
            'face': None,
            'skin_tone': {},
            'timestamp': None,
            'multi_angle_spots': [],
            'face_positions': [],
            'session_frames': 0,
            'aggregated_spots': []
        }
        
        return jsonify({
            'success': True,
            'message': 'Real-time tracking session initialized'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

def create_fallback_analysis():
    """Create analysis from current real-time data when multi-angle data is not available"""
    global latest_realtime_data
    
    try:
        current_spots = latest_realtime_data.get('spots', [])
        current_skin_tone = latest_realtime_data.get('skin_tone', {})
        
        # Process current spots to add confidence scores
        processed_spots = []
        for spot in current_spots:
            processed_spot = spot.copy()
            processed_spot['confidence_score'] = 0.6  # Default confidence for single frame
            processed_spot['detection_count'] = 1
            processed_spot['angles_detected'] = 1
            processed_spots.append(processed_spot)
        
        return {
            'unique_spots': processed_spots,
            'confidence_scores': [{'spot_id': i, 'confidence': 0.6, 'reliability': 'medium'} 
                                 for i in range(len(processed_spots))],
            'avg_skin_tone': current_skin_tone,
            'total_angles': 1,
            'total_detections': len(processed_spots)
        }
        
    except Exception as e:
        return {
            'unique_spots': [],
            'confidence_scores': [],
            'avg_skin_tone': {},
            'total_angles': 0,
            'total_detections': 0,
            'error': str(e)
        }

@app.route('/api/stop_realtime_tracking', methods=['POST'])
def stop_realtime_tracking():
    """Stop real-time tracking and provide comprehensive analysis"""
    global latest_realtime_data
    
    try:
        print("DEBUG: Stop tracking called")
        
        # Check if we have any tracking data
        if not latest_realtime_data:
            print("DEBUG: No realtime data found")
            return jsonify({
                'success': False,
                'message': 'No tracking session found - start real-time tracking first'
            })
        
        print(f"DEBUG: Realtime data keys: {list(latest_realtime_data.keys()) if latest_realtime_data else 'None'}")
        print(f"DEBUG: Session frames: {latest_realtime_data.get('session_frames', 0)}")
        
        # Check for multi-angle data or provide fallback analysis
        has_multi_angle_data = (latest_realtime_data.get('multi_angle_spots') and 
                               len(latest_realtime_data.get('multi_angle_spots', [])) > 0)
        
        print(f"DEBUG: Has multi-angle data: {has_multi_angle_data}")
        print(f"DEBUG: Multi-angle spots count: {len(latest_realtime_data.get('multi_angle_spots', []))}")
        
        if has_multi_angle_data:
            print("DEBUG: Calling aggregate_multi_angle_data")
            # Aggregate spots from all angles
            aggregated_analysis = aggregate_multi_angle_data()
            print(f"DEBUG: Aggregated analysis result: {aggregated_analysis.keys() if aggregated_analysis else 'None'}")
        else:
            print("DEBUG: Using fallback analysis")
            # Fallback: use the last frame data if no multi-angle data
            fallback_analysis = create_fallback_analysis()
            aggregated_analysis = fallback_analysis
            print(f"DEBUG: Fallback analysis result: {aggregated_analysis.keys() if aggregated_analysis else 'None'}")
        
        print("DEBUG: Generating comprehensive recommendations")
        # Generate comprehensive concealer recommendations
        comprehensive_recommendations = generate_comprehensive_recommendations(aggregated_analysis)
        print(f"DEBUG: Recommendations generated: {type(comprehensive_recommendations)}")
        
        print("DEBUG: Generating coverage map")
        coverage_map = generate_coverage_map(aggregated_analysis)
        print(f"DEBUG: Coverage map generated: {type(coverage_map)}")
        
        print("DEBUG: Creating summary image with spots")
        # Create summary image showing face with ALL detected spots from multiple angles
        summary_image = create_summary_image_with_spots(aggregated_analysis, latest_realtime_data)
        print(f"DEBUG: Summary image created: {summary_image is not None}")
        if summary_image:
            print(f"DEBUG: Summary contains {summary_image.get('spots_detected', 0)} spots from {summary_image.get('angles_analyzed', 0)} angles")
        
        # Store final analysis
        final_analysis = {
            'timestamp': datetime.now().isoformat(),
            'session_summary': {
                'total_frames_analyzed': latest_realtime_data.get('session_frames', 0),
                'angles_captured': len(latest_realtime_data.get('face_positions', [])),
                'total_spots_detected': len(aggregated_analysis.get('unique_spots', [])),
                'face_image_summary': summary_image
            },
            'aggregated_spots': aggregated_analysis,
            'concealer_recommendations': comprehensive_recommendations,
            'skin_analysis': aggregated_analysis.get('avg_skin_tone', {}),
            'coverage_map': coverage_map
        }
        
        print("DEBUG: Final analysis created successfully")
        print(f"DEBUG: Final analysis keys: {final_analysis.keys()}")
        
        # Clear real-time data for next session
        latest_realtime_data = {
            'spots': [],
            'face_region': None,
            'skin_tone': {},
            'timestamp': None,
            'multi_angle_spots': [],
            'face_positions': [],
            'session_frames': 0,
            'aggregated_spots': []
        }
        
        print("DEBUG: About to return success response")
        return jsonify({
            'success': True,
            'final_analysis': final_analysis,
            'message': 'Tracking session completed successfully'
        })
        
    except Exception as e:
        print(f"DEBUG: Exception occurred: {str(e)}")
        print(f"DEBUG: Exception type: {type(e)}")
        import traceback
        print(f"DEBUG: Traceback: {traceback.format_exc()}")
        return jsonify({
            'success': False,
            'error': str(e),
            'message': 'Error processing tracking session'
        })

def aggregate_multi_angle_data():
    """Aggregate and analyze spot data from multiple face angles"""
    global latest_realtime_data
    
    try:
        multi_angle_spots = latest_realtime_data.get('multi_angle_spots', [])
        face_positions = latest_realtime_data.get('face_positions', [])
        
        print(f"DEBUG AGGREGATE: Starting aggregation with {len(multi_angle_spots)} angle entries")
        
        if not multi_angle_spots:
            print("DEBUG AGGREGATE: No multi-angle spots found")
            return {'unique_spots': [], 'confidence_scores': [], 'avg_skin_tone': {}}
        
        # Collect all spot data with position tracking
        all_spots_with_positions = []
        skin_tone_samples = []
        
        for i, angle_data in enumerate(multi_angle_spots):
            spots = angle_data.get('spots', [])
            skin_tone = angle_data.get('skin_tone', {})
            position_info = face_positions[i] if i < len(face_positions) else {}
            
            print(f"DEBUG AGGREGATE: Angle {i} has {len(spots)} spots")
            
            for spot in spots:
                spot_with_position = {
                    **spot,
                    'angle_index': i,
                    'face_position': position_info,
                    'detection_confidence': spot.get('contrast_ratio', 0)
                }
                all_spots_with_positions.append(spot_with_position)
            
            if skin_tone.get('rgb'):
                skin_tone_samples.append(skin_tone)
        
        print(f"DEBUG AGGREGATE: Collected {len(all_spots_with_positions)} total spots from all angles")
        
        # Show distribution by facial region
        region_counts = {}
        for spot_data in all_spots_with_positions:
            region = spot_data.get('facial_region', 'unknown')
            region_counts[region] = region_counts.get(region, 0) + 1
        print(f"DEBUG AGGREGATE: Region distribution: {region_counts}")
        
        # Show some sample spots
        if all_spots_with_positions:
            print(f"DEBUG AGGREGATE: Sample spot: {all_spots_with_positions[0]}")
        if len(all_spots_with_positions) > 1:
            print(f"DEBUG AGGREGATE: Another spot: {all_spots_with_positions[-1]}")
        
        # Group similar spots across angles (spatial clustering)
        unique_spots = cluster_spots_across_angles(all_spots_with_positions)
        
        # Fallback: if clustering reduces spots too much, use more spots
        if len(unique_spots) < len(all_spots_with_positions) * 0.3:  # If we lose more than 70% of spots
            print(f"DEBUG AGGREGATE: Clustering too aggressive, using more conservative approach")
            # Use less aggressive clustering or include more individual spots
            unique_spots = conservative_cluster_spots(all_spots_with_positions)
        
        # Emergency fallback: if we still have very few spots, use originals
        if len(unique_spots) < 3 and len(all_spots_with_positions) > 10:
            print(f"DEBUG AGGREGATE: Using original spots without clustering")
            unique_spots = all_spots_with_positions[:20]  # Take up to 20 spots
        
        print(f"DEBUG AGGREGATE: After clustering, found {len(unique_spots)} unique spots")
        
        # Calculate average skin tone from all samples
        avg_skin_tone = calculate_average_skin_tone(skin_tone_samples)
        
        # Generate confidence scores for each unique spot
        confidence_scores = calculate_spot_confidence(unique_spots, len(multi_angle_spots))
        
        return {
            'unique_spots': unique_spots,
            'confidence_scores': confidence_scores,
            'avg_skin_tone': avg_skin_tone,
            'total_angles': len(multi_angle_spots),
            'total_detections': len(all_spots_with_positions)
        }
        
    except Exception as e:
        return {'unique_spots': [], 'confidence_scores': [], 'avg_skin_tone': {}, 'error': str(e)}

def conservative_cluster_spots(spots_with_positions):
    """More conservative spot clustering that preserves more spots"""
    if not spots_with_positions:
        return []
    
    # Use larger proximity threshold for conservative clustering
    proximity_threshold = 3.0  # Increased from 2.0
    clustered = []
    
    for spot_data in spots_with_positions:
        x, y = spot_data['position']
        merged = False
        
        for cluster in clustered:
            cluster_x, cluster_y = cluster['position']
            distance = np.sqrt((x - cluster_x)**2 + (y - cluster_y)**2)
            
            if distance <= proximity_threshold:
                # Merge spots - keep the darker one
                if spot_data['darkness'] > cluster['darkness']:
                    cluster.update(spot_data)
                merged = True
                break
        
        if not merged:
            clustered.append(spot_data.copy())
    
    return clustered

def cluster_spots_across_angles(spots_with_positions):
    """Cluster similar spots detected across different angles"""
    if not spots_with_positions:
        return []
    
    unique_spots = []
    used_spots = set()
    
    # Sort spots by contrast ratio (highest first)
    spots_with_positions.sort(key=lambda x: x.get('contrast_ratio', 0), reverse=True)
    
    for i, spot in enumerate(spots_with_positions):
        if i in used_spots:
            continue
            
        # Start a new cluster with this spot
        cluster = [spot]
        spot_center = (spot['x'] + spot['width']//2, spot['y'] + spot['height']//2)
        used_spots.add(i)
        
        # Find similar spots (within proximity threshold)
        for j, other_spot in enumerate(spots_with_positions):
            if j in used_spots or j <= i:
                continue
                
            other_center = (other_spot['x'] + other_spot['width']//2, 
                          other_spot['y'] + other_spot['height']//2)
            
            # Calculate distance between spot centers
            distance = ((spot_center[0] - other_center[0])**2 + 
                       (spot_center[1] - other_center[1])**2)**0.5
            
            # Group spots that are close to each other (likely same spot in different angles)
            # Make proximity threshold more conservative to avoid over-clustering
            base_size = max(spot.get('width', 10), spot.get('height', 10))
            proximity_threshold = base_size * 2.0  # Increased from 1.5 to 2.0 for better separation
            
            if distance < proximity_threshold:
                cluster.append(other_spot)
                used_spots.add(j)
        
        # Create representative spot from cluster
        if cluster:
            representative_spot = create_representative_spot(cluster)
            unique_spots.append(representative_spot)
    
    return unique_spots

def create_representative_spot(cluster):
    """Create a representative spot from a cluster of similar spots"""
    if not cluster:
        return None
    
    # Calculate average position and size
    avg_x = sum(spot['x'] for spot in cluster) // len(cluster)
    avg_y = sum(spot['y'] for spot in cluster) // len(cluster)
    avg_width = sum(spot['width'] for spot in cluster) // len(cluster)
    avg_height = sum(spot['height'] for spot in cluster) // len(cluster)
    
    # Take the highest contrast ratio
    max_contrast = max(spot.get('contrast_ratio', 0) for spot in cluster)
    
    # Count detections across angles
    angles_detected = len(set(spot.get('angle_index', 0) for spot in cluster))
    
    # Average severity
    avg_severity = sum(spot.get('severity', 0.5) for spot in cluster) / len(cluster)
    
    # Preserve facial region from the first spot (they should be similar since clustered)
    facial_region = cluster[0].get('facial_region', 'unknown_region')
    
    # Preserve other important data
    spot_id = cluster[0].get('spot_id', 0)
    
    return {
        'x': avg_x,
        'y': avg_y,
        'width': avg_width,
        'height': avg_height,
        'contrast_ratio': max_contrast,
        'severity': avg_severity,
        'detection_count': len(cluster),
        'angles_detected': angles_detected,
        'confidence_score': min(1.0, angles_detected / 3.0),  # Higher confidence if detected in multiple angles
        'facial_region': facial_region,  # Preserve facial region
        'spot_id': spot_id,
        'angle_index': cluster[0].get('angle_index', 0)  # Keep reference angle
    }

def calculate_average_skin_tone(skin_tone_samples):
    """Calculate average skin tone from multiple samples"""
    if not skin_tone_samples:
        return {}
    
    try:
        # Average RGB values
        total_r = sum(tone.get('rgb', [0,0,0])[0] for tone in skin_tone_samples)
        total_g = sum(tone.get('rgb', [0,0,0])[1] for tone in skin_tone_samples)
        total_b = sum(tone.get('rgb', [0,0,0])[2] for tone in skin_tone_samples)
        
        count = len(skin_tone_samples)
        avg_rgb = [total_r // count, total_g // count, total_b // count]
        
        # Determine most common category and undertone
        categories = [tone.get('category', 'medium') for tone in skin_tone_samples]
        undertones = [tone.get('undertone_name', 'neutral') for tone in skin_tone_samples]
        
        most_common_category = max(set(categories), key=categories.count)
        most_common_undertone = max(set(undertones), key=undertones.count)
        
        # Average confidence
        avg_confidence = sum(tone.get('analysis_confidence', 50) for tone in skin_tone_samples) / count
        
        return {
            'category': most_common_category,
            'undertone_name': most_common_undertone,
            'rgb': avg_rgb,
            'hex': f"#{avg_rgb[0]:02x}{avg_rgb[1]:02x}{avg_rgb[2]:02x}",
            'analysis_confidence': avg_confidence,
            'sample_count': count
        }
        
    except Exception as e:
        return {'error': str(e)}

def calculate_spot_confidence(unique_spots, total_angles):
    """Calculate confidence scores for detected spots"""
    confidence_scores = []
    
    for spot in unique_spots:
        base_confidence = spot.get('confidence_score', 0.5)
        
        # Boost confidence based on detection consistency
        consistency_boost = spot.get('angles_detected', 1) / max(total_angles, 1)
        
        # Boost confidence based on contrast ratio
        contrast_boost = min(1.0, spot.get('contrast_ratio', 0) / 2.0)
        
        # Final confidence score
        final_confidence = min(1.0, base_confidence * 0.4 + consistency_boost * 0.4 + contrast_boost * 0.2)
        
        confidence_scores.append({
            'spot_id': len(confidence_scores),
            'confidence': final_confidence,
            'reliability': 'high' if final_confidence > 0.7 else 'medium' if final_confidence > 0.4 else 'low'
        })
    
    return confidence_scores

def generate_comprehensive_recommendations(aggregated_analysis):
    """Generate comprehensive concealer recommendations based on aggregated data"""
    unique_spots = aggregated_analysis.get('unique_spots', [])
    avg_skin_tone = aggregated_analysis.get('avg_skin_tone', {})
    
    if not unique_spots or not avg_skin_tone:
        return {'message': 'Insufficient data for recommendations'}
    
    # Group spots by severity for targeted recommendations
    high_priority_spots = [spot for spot in unique_spots if spot.get('severity', 0) > 0.7]
    medium_priority_spots = [spot for spot in unique_spots if 0.4 <= spot.get('severity', 0) <= 0.7]
    low_priority_spots = [spot for spot in unique_spots if spot.get('severity', 0) < 0.4]
    
    recommendations = {
        'primary_concealer': get_simple_concealer_recommendation(avg_skin_tone, 'primary'),
        'targeted_recommendations': [],
        'application_strategy': generate_application_strategy(unique_spots),
        'coverage_plan': {
            'high_priority_spots': len(high_priority_spots),
            'medium_priority_spots': len(medium_priority_spots),
            'low_priority_spots': len(low_priority_spots)
        }
    }
    
    # Generate specific recommendations for different spot groups
    if high_priority_spots:
        recommendations['targeted_recommendations'].append({
            'priority': 'high',
            'spot_count': len(high_priority_spots),
            'concealer': get_simple_concealer_recommendation(avg_skin_tone, 'high_coverage'),
            'technique': 'Pat and blend with small brush or finger, build coverage gradually'
        })
    
    if medium_priority_spots:
        recommendations['targeted_recommendations'].append({
            'priority': 'medium',
            'spot_count': len(medium_priority_spots),
            'concealer': get_simple_concealer_recommendation(avg_skin_tone, 'medium_coverage'),
            'technique': 'Light dabbing motion, blend edges well'
        })
    
    if low_priority_spots:
        recommendations['targeted_recommendations'].append({
            'priority': 'low',
            'spot_count': len(low_priority_spots),
            'concealer': get_simple_concealer_recommendation(avg_skin_tone, 'light_coverage'),
            'technique': 'Gentle blending, may only need color correction'
        })
    
    return recommendations

def generate_application_strategy(spots):
    """Generate step-by-step application strategy"""
    if not spots:
        return []
    
    strategy = [
        "1. Start with a clean, moisturized face",
        "2. Apply primer in areas with spots for better longevity",
        f"3. Begin with high-priority spots (darkest/most visible) - {len([s for s in spots if s.get('severity', 0) > 0.7])} spots identified",
        "4. Use patting motion, don't rub - build coverage gradually",
        "5. Blend edges carefully to avoid harsh lines",
        "6. Apply foundation over concealer for natural finish",
        "7. Set with powder for long-lasting coverage"
    ]
    
    return strategy

def generate_coverage_map(aggregated_analysis):
    """Generate a coverage map showing spot distribution"""
    unique_spots = aggregated_analysis.get('unique_spots', [])
    
    if not unique_spots:
        return {'regions': [], 'total_spots': 0}
    
    # Analyze spot distribution across face regions
    regions = {
        'forehead': 0,
        'left_cheek': 0,
        'right_cheek': 0,
        'nose': 0,
        'chin': 0,
        'other': 0
    }
    
    # This is a simplified region mapping - could be enhanced with actual face landmark detection
    for spot in unique_spots:
        y_pos = spot['y']
        x_pos = spot['x']
        
        # Simple region classification based on position (assumes standard face orientation)
        if y_pos < 100:  # Upper region
            regions['forehead'] += 1
        elif y_pos > 250:  # Lower region
            regions['chin'] += 1
        elif x_pos < 150:  # Left side
            regions['left_cheek'] += 1
        elif x_pos > 250:  # Right side
            regions['right_cheek'] += 1
        else:  # Center
            regions['nose'] += 1
    
    return {
        'regions': regions,
        'total_spots': len(unique_spots),
        'distribution_analysis': 'Multi-angle analysis complete'
    }

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
