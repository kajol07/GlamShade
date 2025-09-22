const video = document.getElementById("video");
const cmdInput = document.getElementById("command");
const sendBtn = document.getElementById("send");
const respDiv = document.getElementById("response");
const analyzeBtn = document.getElementById("analyze-btn");
const clearBtn = document.getElementById("clear-btn");
const multiAngleBtn = document.getElementById("multi-angle-btn");
const overlay = document.getElementById("overlay");
const ctx = overlay.getContext("2d");

let isAnalyzing = false;
let isTracking = false;
let trackingInterval = null;
let lastTrackingTime = 0;
let frameSkipCounter = 0;
let cachedSpots = [];
let facePosition = null;
let isMultiAngleCapture = false;
let multiAngleSession = null;

function resizeOverlay() {
  const rect = video.getBoundingClientRect();
  overlay.width = video.videoWidth || rect.width;
  overlay.height = video.videoHeight || rect.height;
}

async function startCamera(){
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    video.srcObject = stream;
    video.addEventListener("loadedmetadata", resizeOverlay);
    video.addEventListener("resize", resizeOverlay);
  } catch (err){
    respDiv.textContent = "Camera access denied or not available: " + err.message;
  }
}

async function captureImage() {
  // Check if video is ready and has valid dimensions
  if (!video.videoWidth || !video.videoHeight || video.readyState < 2) {
    console.warn("Video not ready for capture - dimensions:", video.videoWidth, "x", video.videoHeight, "readyState:", video.readyState);
    return null;
  }

  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const context = canvas.getContext("2d");

  context.scale(-1, 1);
  context.drawImage(video, -canvas.width, 0, canvas.width, canvas.height);

  return canvas.toDataURL("image/jpeg", 0.8);
}

async function analyzeFace() {
  if (isAnalyzing) return;
  isAnalyzing = true;
  analyzeBtn.textContent = "Analyzing...";
  analyzeBtn.disabled = true;

  try {
    const imageData = await captureImage();
    
    // Check if image capture was successful
    if (!imageData) {
      respDiv.innerHTML = '<div style="color: #dc3545;">Error: Camera not ready. Please wait for the camera to fully load.</div>';
      return;
    }
    
    const response = await fetch("/api/analyze_face", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image: imageData })
    });

    const result = await response.json();

    if (result.error) {
      respDiv.innerHTML = `<div style="color: red;">Error: ${result.error}</div>`;
      return;
    }

    ctx.clearRect(0, 0, overlay.width, overlay.height);

    // Draw face boundary
    if (result.face) {
      const face = result.face;
      ctx.strokeStyle = "#00ff00";
      ctx.lineWidth = 2;
      ctx.strokeRect(face.x, face.y, face.width, face.height);
    }

    // Draw contrast regions instead of spots
    if (result.contrast_analysis && result.contrast_analysis.regional_analysis) {
      drawContrastRegions(result.contrast_analysis.regional_analysis, result.face);
    }

    // Display contrast-based analysis results
    displayContrastAnalysisResults(result);

  } catch (error) {
    respDiv.innerHTML = `<div style="color: red;">Analysis failed: ${error.message}</div>`;
  } finally {
    isAnalyzing = false;
    analyzeBtn.textContent = "Analyze Face";
    analyzeBtn.disabled = false;
  }
}

function drawContrastRegions(regionalAnalysis, face) {
  if (!face) return;
  
  Object.entries(regionalAnalysis).forEach(([regionName, regionData]) => {
    const coords = regionData.coordinates;
    if (!coords) return;
    
    // Map quality score to color intensity
    const quality = regionData.quality_score;
    let color;
    let alpha = 0.4;
    
    if (quality >= 80) {
      color = "0, 255, 0"; // Green for excellent
    } else if (quality >= 60) {
      color = "255, 255, 0"; // Yellow for good
    } else if (quality >= 40) {
      color = "255, 165, 0"; // Orange for moderate
    } else {
      color = "255, 0, 0"; // Red for needs attention
    }
    
    // Draw region boundary
    ctx.strokeStyle = `rgba(${color}, 0.8)`;
    ctx.fillStyle = `rgba(${color}, ${alpha * 0.3})`;
    ctx.lineWidth = 2;
    
    ctx.fillRect(face.x + coords.x, face.y + coords.y, coords.width, coords.height);
    ctx.strokeRect(face.x + coords.x, face.y + coords.y, coords.width, coords.height);
    
    // Add region label
    ctx.fillStyle = "white";
    ctx.font = "bold 11px Arial";
    ctx.strokeStyle = "black";
    ctx.lineWidth = 3;
    
    const labelX = face.x + coords.x + 5;
    const labelY = face.y + coords.y + 15;
    const displayName = regionName.replace('_', ' ').toUpperCase();
    
    ctx.strokeText(displayName, labelX, labelY);
    ctx.fillText(displayName, labelX, labelY);
    
    // Add quality score
    ctx.font = "10px Arial";
    ctx.strokeText(`${Math.round(quality)}`, labelX, labelY + 12);
    ctx.fillText(`${Math.round(quality)}`, labelX, labelY + 12);
  });
}

function displayContrastAnalysisResults(result) {
  let resultHtml = `<div class="analysis-header"><strong>🔬 ${result.message}</strong></div>`;
  
  // Overall assessment
  if (result.overall_assessment) {
    resultHtml += `<div class="overall-assessment">
      <strong>📋 Overall Assessment:</strong><br>
      ${result.overall_assessment}
    </div>`;
  }
  
  // Display skin tone analysis
  if (result.skin_tone) {
    const skinTone = result.skin_tone;
    resultHtml += `<div class="skin-tone-info">
      <strong>🎨 Your Skin Analysis:</strong><br>
      <span style="display: inline-block; width: 20px; height: 20px; background-color: ${skinTone.hex}; border: 1px solid #ccc; margin-right: 8px; vertical-align: middle;"></span>
      ${skinTone.category.charAt(0).toUpperCase() + skinTone.category.slice(1)} tone, ${skinTone.undertone.replace('undertone_', '')} undertone
    </div>`;
  }
  
  // Display enhanced regional insights
  if (result.regional_insights && result.regional_insights.length > 0) {
    resultHtml += '<div class="regional-insights"><strong>🎯 Your Facial Skin Analysis:</strong></div>';
    
    result.regional_insights.forEach((insight) => {
      const quality = Math.round(insight.quality_score);
      
      // Enhanced color coding based on severity
      let severityColor = '#44aa44';
      let bgColor = '#f0f9f0';
      if (insight.severity === 'excellent') {
        severityColor = '#28a745'; bgColor = '#e8f5e9';
      } else if (insight.severity === 'good') {
        severityColor = '#6c757d'; bgColor = '#f8f9fa';
      } else if (insight.severity === 'moderate') {
        severityColor = '#ffc107'; bgColor = '#fff8e1';
      } else if (insight.severity === 'needs_attention') {
        severityColor = '#fd7e14'; bgColor = '#fff3cd';
      } else if (insight.severity === 'high_priority') {
        severityColor = '#dc3545'; bgColor = '#f8d7da';
      }
      
      resultHtml += `
        <div class="region-insight" style="background: ${bgColor}; border-left: 5px solid ${severityColor}; padding: 15px; margin: 12px 0; border-radius: 8px;">
          <div class="region-header" style="margin-bottom: 10px;">
            <h4 style="margin: 0; color: ${severityColor}; display: flex; align-items: center;">
              <span style="font-size: 1.2em; margin-right: 8px;">${insight.emoji}</span>
              ${insight.display_name} 
              <span style="margin-left: 10px; font-size: 0.9em;">${insight.severity_emoji} ${quality}/100</span>
            </h4>
          </div>
          
          <div class="region-analysis" style="margin-bottom: 12px;">
            <p style="margin: 8px 0; font-weight: 500; color: #333;">${insight.user_description}</p>
            <div style="background: rgba(255,255,255,0.7); padding: 8px; border-radius: 4px; margin: 8px 0;">
              <strong style="color: ${severityColor};">📋 Next Steps:</strong> ${insight.immediate_action}
            </div>
            <div style="font-size: 0.9em; color: #666;">
              <strong>⏱️ Timeline:</strong> ${insight.timeline} | 
              <strong>💄 Concealer:</strong> ${insight.concealer_need}
            </div>
          </div>
          
          <div class="action-plan" style="background: rgba(255,255,255,0.9); padding: 10px; border-radius: 4px; margin: 8px 0;">
            <strong>✅ Action Plan:</strong>
            <ol style="margin: 8px 0; padding-left: 20px;">
              ${insight.action_steps.map(step => `<li style="margin: 3px 0;">${step}</li>`).join('')}
            </ol>
          </div>
          
          ${insight.product_recommendations ? `
          <div class="product-recommendations" style="background: rgba(135,206,250,0.1); padding: 8px; border-radius: 4px; margin-top: 8px;">
            <strong>🧴 Recommended Products:</strong>
            <div style="font-size: 0.9em; margin-top: 5px;">
              • <strong>Cleanser:</strong> ${insight.product_recommendations.cleanser}<br>
              • <strong>Treatment:</strong> ${insight.product_recommendations.treatment}<br>
              • <strong>Moisturizer:</strong> ${insight.product_recommendations.moisturizer}
            </div>
          </div>` : ''}
        </div>
      `;
    });
    
    // Add overall progress tracking section
    const avgQuality = Math.round(result.regional_insights.reduce((sum, insight) => sum + insight.quality_score, 0) / result.regional_insights.length);
    resultHtml += `
      <div class="progress-tracking" style="background: #e3f2fd; border: 2px solid #2196f3; padding: 15px; border-radius: 8px; margin: 15px 0;">
        <h4 style="color: #1976d2; margin-bottom: 10px;">📊 Your Progress Roadmap</h4>
        <div style="margin-bottom: 10px;">
          <strong>Overall Skin Quality Score:</strong> 
          <span style="font-size: 1.2em; font-weight: bold; color: ${avgQuality >= 70 ? '#28a745' : avgQuality >= 50 ? '#ffc107' : '#dc3545'};">
            ${avgQuality}/100
          </span>
        </div>
        <div style="font-size: 0.9em; color: #333;">
          <p><strong>💡 Pro Tip:</strong> Take a photo today and compare after 4 weeks of following your action plans!</p>
          <p><strong>🏆 Goal:</strong> Aim to improve each region's score by 10-15 points within 8 weeks.</p>
        </div>
      </div>
    `;
  }
  
  // Display recommendations
  if (result.recommendations) {
    const rec = result.recommendations;
    resultHtml += `<div class="recommendations">
      <strong>💡 Personalized Recommendations:</strong><br>
      <div style="margin: 5px 0;">
        <strong>Best Region:</strong> ${rec.most_uniform_region?.replace('_', ' ') ?? 'N/A'}<br>
        <strong>Focus Area:</strong> ${rec.needs_most_attention?.replace('_', ' ') ?? 'N/A'}<br>
        <strong>Overall Score:</strong> <span style="color: ${rec.overall_skin_quality >= 70 ? '#44aa44' : rec.overall_skin_quality >= 50 ? '#dddd44' : '#dd4444'}; font-weight: bold;">
          ${Math.round(rec.overall_skin_quality)}/100
        </span>
      </div>
    </div>`;
  }
  
  // Display concealer recommendations with enhanced user guidance
  console.log('Concealer recommendations data:', result.concealer_recommendations);
  if (result.concealer_recommendations && (result.concealer_recommendations.regional_recommendations || result.concealer_recommendations.general_guidance)) {
    console.log('Regional recommendations:', result.concealer_recommendations.regional_recommendations);
    resultHtml += displayEnhancedConcealerRecommendations(result.concealer_recommendations);
  } else {
    console.log('No concealer recommendations found in result, adding default section');
    // Always show concealer section with default guidance
    resultHtml += `
      <div class="concealer-recommendations" style="background: linear-gradient(135deg, #ffeaa7, #fab1a0); padding: 20px; border-radius: 12px; margin: 20px 0; border: 2px solid #e17055;">
        <h3 style="color: #2d3436; margin-bottom: 15px; display: flex; align-items: center;">
          <span style="font-size: 1.3em; margin-right: 10px;">💄</span>
          Personalized Concealer Recommendations
        </h3>
        <div style="background: rgba(255,255,255,0.9); padding: 15px; border-radius: 8px; margin-bottom: 15px;">
          <h4 style="color: #e17055; margin-bottom: 10px;">🎨 General Concealer Guidance</h4>
          <p><strong>Based on your facial analysis:</strong></p>
          <ul style="margin: 10px 0; padding-left: 20px; line-height: 1.6;">
            <li>🔍 Choose a concealer that matches your exact skin tone</li>
            <li>🎨 Apply concealer after foundation for the most natural look</li>
            <li>✨ Set with translucent powder to prevent creasing</li>
            <li>🟠 For dark spots, consider using a color corrector first (peach/orange tones work best)</li>
            <li>🖌️ Use a small brush for precision application on spots</li>
            <li>👆 Blend outward from the center using gentle patting motions</li>
          </ul>
        </div>
        <div style="background: rgba(135,206,250,0.2); padding: 10px; border-radius: 6px; margin-top: 10px;">
          <strong style="color: #0984e3;">💡 Pro Tip:</strong> 
          Take this analysis to a beauty counter for personalized shade matching based on your specific skin tone and undertone!
        </div>
      </div>
    `;
  }
  
  respDiv.innerHTML = resultHtml;
}

function displayEnhancedConcealerRecommendations(concealerRec) {
  console.log('displayEnhancedConcealerRecommendations called with:', concealerRec);
  
  if (!concealerRec) {
    return `
      <div class="concealer-recommendations" style="background: linear-gradient(135deg, #ffeaa7, #fab1a0); padding: 20px; border-radius: 12px; margin: 20px 0; border: 2px solid #e17055;">
        <h3 style="color: #2d3436; margin-bottom: 15px; display: flex; align-items: center;">
          <span style="font-size: 1.3em; margin-right: 10px;">💄</span>
          Personalized Concealer Recommendations
        </h3>
        <p>Based on your multi-angle dark spot analysis:</p>
        <p><strong>No specific concealer recommendations available for this analysis.</strong></p>
      </div>
    `;
  }
  
  if (!concealerRec.regional_recommendations || Object.keys(concealerRec.regional_recommendations).length === 0) {
    // Show general guidance even if no regional recommendations
    let concealerHtml = `
      <div class="concealer-recommendations" style="background: linear-gradient(135deg, #ffeaa7, #fab1a0); padding: 20px; border-radius: 12px; margin: 20px 0; border: 2px solid #e17055;">
        <h3 style="color: #2d3436; margin-bottom: 15px; display: flex; align-items: center;">
          <span style="font-size: 1.3em; margin-right: 10px;">💄</span>
          Your Personalized Concealer Guide
        </h3>
        <div class="no-regional-recs" style="background: rgba(255,255,255,0.9); padding: 15px; border-radius: 8px; margin-bottom: 15px;">
          <h4 style="color: #e17055; margin-bottom: 10px;">🎨 General Concealer Guidance</h4>
          <p>Your skin analysis shows good overall quality. Here are some general concealer tips:</p>
          <ul style="margin: 10px 0; padding-left: 20px;">
            <li>Use a concealer that matches your skin tone exactly</li>
            <li>Apply concealer after foundation for best results</li>
            <li>Set with translucent powder to prevent creasing</li>
            <li>For dark spots, consider a color corrector first</li>
          </ul>
        </div>
    `;
    
    // Add general guidance if available
    if (concealerRec.general_guidance && concealerRec.general_guidance.primary_concealer) {
      const general = concealerRec.general_guidance.primary_concealer;
      concealerHtml += `
        <div class="general-guidance" style="background: rgba(255,255,255,0.9); padding: 15px; border-radius: 8px; margin-bottom: 15px; border-left: 4px solid #00b894;">
          <h4 style="color: #00b894; margin-bottom: 10px;">🎨 Your Perfect Match</h4>
          <div style="margin-bottom: 8px;">
            <strong>Your Skin Type:</strong> <span style="background: #dff0d8; padding: 2px 6px; border-radius: 4px;">${general.skin_match}</span>
          </div>
          <div style="margin-bottom: 8px;">
            <strong>Recommended Shades:</strong> 
            <div style="margin-top: 5px;">
              ${general.recommended_shades ? general.recommended_shades.map(shade => 
                `<span style="background: #f8f9fa; border: 1px solid #dee2e6; padding: 4px 8px; margin: 2px; border-radius: 4px; display: inline-block;">${shade}</span>`
              ).join('') : '<em>Consult beauty advisor for perfect match</em>'}
            </div>
          </div>
        </div>
      `;
    }
    
    concealerHtml += '</div>';
    return concealerHtml;
  }
  
  let concealerHtml = `
    <div class="concealer-recommendations" style="background: linear-gradient(135deg, #ffeaa7, #fab1a0); padding: 20px; border-radius: 12px; margin: 20px 0; border: 2px solid #e17055;">
      <h3 style="color: #2d3436; margin-bottom: 15px; display: flex; align-items: center;">
        <span style="font-size: 1.3em; margin-right: 10px;">💄</span>
        Your Personalized Concealer Guide
      </h3>
  `;
  
  // General guidance with user-friendly language
  if (concealerRec.general_guidance && concealerRec.general_guidance.primary_concealer) {
    const general = concealerRec.general_guidance.primary_concealer;
    concealerHtml += `
      <div class="general-guidance" style="background: rgba(255,255,255,0.9); padding: 15px; border-radius: 8px; margin-bottom: 15px; border-left: 4px solid #00b894;">
        <h4 style="color: #00b894; margin-bottom: 10px;">🎨 Your Perfect Match</h4>
        <div style="margin-bottom: 8px;">
          <strong>Your Skin Type:</strong> <span style="background: #dff0d8; padding: 2px 6px; border-radius: 4px;">${general.skin_match}</span>
        </div>
        <div style="margin-bottom: 8px;">
          <strong>Recommended Shades:</strong> 
          <div style="margin-top: 5px;">
            ${general.recommended_shades ? general.recommended_shades.map(shade => 
              `<span style="background: #f8f9fa; border: 1px solid #dee2e6; padding: 4px 8px; margin: 2px; border-radius: 4px; display: inline-block;">${shade}</span>`
            ).join('') : '<em>Consult beauty advisor for perfect match</em>'}
          </div>
        </div>
      </div>
    `;
  }
  
  // Priority regions with actionable advice
  const priorityRegions = Object.entries(concealerRec.regional_recommendations)
    .filter(([_, data]) => data.region_priority === 'high')
    .slice(0, 3); // Show top 3 priority regions
  
  if (priorityRegions.length > 0) {
    concealerHtml += `
      <div class="priority-regions">
        <h4 style="color: #2d3436; margin-bottom: 15px;">🎯 Priority Treatment Areas</h4>
    `;
    
    priorityRegions.forEach(([region, data]) => {
      const regionName = region.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase());
      const product = data.products[0];
      
      // Determine urgency color
      let urgencyColor = '#e17055';
      let urgencyBg = '#ffeaa7';
      if (data.estimated_improvement.includes('significant')) {
        urgencyColor = '#00b894';
        urgencyBg = '#d1f2eb';
      }
      
      concealerHtml += `
        <div class="priority-region" style="background: ${urgencyBg}; padding: 15px; margin: 10px 0; border-left: 5px solid ${urgencyColor}; border-radius: 8px;">
          <h5 style="margin: 0 0 10px 0; color: ${urgencyColor}; display: flex; align-items: center;">
            <span style="font-size: 1.1em; margin-right: 8px;">📍</span>
            ${regionName}
          </h5>
          
          ${data.products.map(productRec => {
            const product = productRec.product;
            return `
              <div class="product-recommendation" style="background: rgba(255,255,255,0.8); padding: 12px; border-radius: 6px; margin: 8px 0; border: 1px solid rgba(0,0,0,0.1);">
                <div class="product-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                  <div>
                    <strong style="color: #2d3436; font-size: 1.1em;">🛍️ ${product.brand}</strong>
                    <div style="color: #636e72; font-size: 0.9em;">${product.product}</div>
                  </div>
                  <div style="text-align: right;">
                    <div style="font-weight: bold; color: #00b894; font-size: 1.1em;">${product.price}</div>
                    <div style="font-size: 0.8em; color: #666;">⭐ ${product.rating}</div>
                  </div>
                </div>
                
                <div class="product-details" style="margin: 8px 0;">
                  <div style="margin-bottom: 6px;">
                    <strong>Coverage:</strong> <span style="background: #e8f5e9; padding: 2px 6px; border-radius: 4px; font-size: 0.9em;">${productRec.coverage_need}</span>
                  </div>
                  <div style="margin-bottom: 6px; font-size: 0.9em;">
                    <strong>✨ Key Features:</strong> ${product.key_features.join(', ')}
                  </div>
                  <div style="margin-bottom: 8px; font-size: 0.9em;">
                    <strong>🖌️ Application:</strong> ${productRec.application_technique}
                  </div>
                </div>
                
                <div class="where-to-buy" style="background: #f8f9fa; padding: 8px; border-radius: 4px; margin-top: 8px;">
                  <strong style="color: #495057; font-size: 0.9em;">🛒 Available at:</strong>
                  <div style="margin-top: 4px;">
                    ${product.where_to_buy.map(store => 
                      `<span style="background: #007bff; color: white; padding: 3px 8px; margin: 2px; border-radius: 12px; font-size: 0.8em; display: inline-block; cursor: pointer;" 
                             onclick="window.open('${getStoreUrl(store, product)}', '_blank')">${store}</span>`
                    ).join('')}
                  </div>
                </div>
                
                <div style="font-size: 0.9em; color: #00b894; font-weight: 500; margin-top: 8px;">
                  <strong>📈 Expected Results:</strong> ${data.estimated_improvement}
                </div>
              </div>
            `;
          }).join('')}
        </div>
      `;
    });
    
    concealerHtml += '</div>';
  }
  
  // Application steps with visual guidance
  if (concealerRec.general_guidance && concealerRec.general_guidance.primary_concealer && 
      concealerRec.general_guidance.primary_concealer.application_order) {
    concealerHtml += `
      <div class="application-steps" style="background: rgba(255,255,255,0.9); padding: 15px; border-radius: 8px; margin-top: 15px; border: 2px dashed #74b9ff;">
        <h4 style="color: #0984e3; margin-bottom: 15px; display: flex; align-items: center;">
          <span style="margin-right: 8px;">📝</span>
          Step-by-Step Application Guide
        </h4>
        <ol style="margin: 10px 0; padding-left: 25px; line-height: 1.6;">
    `;
    
    concealerRec.general_guidance.primary_concealer.application_order.forEach((step, index) => {
      const stepEmojis = ['🧼', '🎨', '🖌️', '✨', '☀️'];
      const emoji = stepEmojis[index] || '👍';
      concealerHtml += `<li style="margin: 8px 0; color: #2d3436;"><span style="margin-right: 6px;">${emoji}</span>${step}</li>`;
    });
    
    concealerHtml += `
        </ol>
        <div style="background: #e8f5e9; padding: 10px; border-radius: 6px; margin-top: 10px;">
          <strong style="color: #28a745;">💡 Pro Tip:</strong> Always blend outward from the center of dark spots for the most natural look!
        </div>
      </div>
    `;
  }
  
  concealerHtml += '</div>';
  return concealerHtml;
}

function displayConcealerRecommendations(result, isFromRealTime = false) {
  // Enhanced result display with tone-matching concealer recommendations
  let resultHtml = `<div class="spot-info"><strong>${result.message}</strong></div>`;
  
  if (isFromRealTime) {
    resultHtml += `<div class="realtime-info">
      <strong>📊 Real-Time Session Summary:</strong><br>
      Total spots tracked: ${result.realtime_session_info?.total_spots_tracked || 0}<br>
      Session time: ${result.realtime_session_info?.tracking_duration ? new Date(result.realtime_session_info.tracking_duration).toLocaleTimeString() : 'N/A'}
    </div>`;
  }
  
  // Display skin tone analysis
  if (result.skin_tone) {
    const skinTone = result.skin_tone;
    resultHtml += `<div class="skin-tone-info">
      <strong>🎨 Your Skin Analysis:</strong><br>
      <span style="display: inline-block; width: 20px; height: 20px; background-color: ${skinTone.hex}; border: 1px solid #ccc; margin-right: 8px; vertical-align: middle;"></span>
      ${skinTone.category.charAt(0).toUpperCase() + skinTone.category.slice(1)} tone, ${skinTone.undertone.replace('undertone_', '')} undertone
    </div>`;
  }
  
  if (result.spots.length > 0) {
    resultHtml += '<div class="spot-info"><strong>💄 Tone-Matching Concealer Recommendations:</strong></div>';
    result.spots.forEach((spot, index) => {
      const contrastInfo = spot.contrast_ratio ? ` - ${Math.round(spot.contrast_ratio * 100)}% contrast` : "";
      const contrastLevel = spot.contrast_ratio > 0.25 ? "🔴 High" : spot.contrast_ratio > 0.18 ? "🟡 Medium" : "🟢 Low";
      
      resultHtml += `<div class="concealer-spot">
        <div class="spot-header"><strong>Spot ${index + 1}</strong>: ${Math.round(spot.area || 100)}px² area${contrastInfo} ${contrastLevel ? `(${contrastLevel})` : ''}</div>`;
      
      // Show spot color vs surrounding color comparison
      if (spot.spot_color && spot.surrounding_color) {
        const spotHex = `#${spot.spot_color[0].toString(16).padStart(2,'0')}${spot.spot_color[1].toString(16).padStart(2,'0')}${spot.spot_color[2].toString(16).padStart(2,'0')}`;
        const surroundHex = `#${spot.surrounding_color[0].toString(16).padStart(2,'0')}${spot.surrounding_color[1].toString(16).padStart(2,'0')}${spot.surrounding_color[2].toString(16).padStart(2,'0')}`;
        
        resultHtml += `<div class="color-comparison">
          <strong>Color Analysis:</strong><br>
          <span style="display: inline-block; width: 16px; height: 16px; background-color: ${spotHex}; border: 1px solid #ccc; margin-right: 4px; vertical-align: middle;"></span>
          Spot color → 
          <span style="display: inline-block; width: 16px; height: 16px; background-color: ${surroundHex}; border: 1px solid #ccc; margin: 0 4px; vertical-align: middle;"></span>
          Surrounding skin
        </div>`;
      }
      
      // Show tone-matching concealer recommendation
      if (spot.tone_matching_concealer) {
        const concealer = spot.tone_matching_concealer;
        resultHtml += '<div class="concealer-recommendations">🎨 <strong>Seamless Tone Match:</strong><br>';
        
        if (concealer.ideal_tone) {
          resultHtml += `
            <div class="ideal-tone">
              <span style="display: inline-block; width: 16px; height: 16px; background-color: ${concealer.ideal_tone.hex}; border: 1px solid #ccc; margin-right: 6px; vertical-align: middle;"></span>
              <strong>Target Tone:</strong> ${concealer.ideal_tone.hex}
            </div>`;
        }
        
        if (concealer.recommended_concealer) {
          const rec = concealer.recommended_concealer;
          resultHtml += `
            <div class="concealer-item">
              <span style="display: inline-block; width: 16px; height: 16px; background-color: ${rec.hex}; border: 1px solid #ccc; margin-right: 6px; vertical-align: middle;"></span>
              <strong>${rec.brand}</strong> - ${rec.shade}
            </div>`;
        }
        
        if (concealer.blending_strategy) {
          resultHtml += `<div class="blending-strategy">🖌️ <strong>Blending Technique:</strong> ${concealer.blending_strategy}</div>`;
        }
        
        resultHtml += '</div>';
      }
      
      // Application tip
      if (spot.application_tip) {
        resultHtml += `<div class="application-tip">💡 <em>${spot.application_tip}</em></div>`;
      }
      
      resultHtml += '</div>';
    });
    resultHtml += '<div class="spot-info"><em>✨ Each recommendation is customized to seamlessly blend your dark spots with surrounding skin tone!</em></div>';
  } else {
    resultHtml += '<div class="spot-info" style="background:#d4edda; border-color:#c3e6cb;">✨ Excellent! No significant high-contrast dark spots detected on your facial area.</div>';
  }
  
  respDiv.innerHTML = resultHtml;
  
  // Initialize AI Agent after displaying results
  if (result.spots && result.spots.length > 0) {
    setTimeout(() => {
      initializeAIAgent();
    }, 500); // Small delay to ensure DOM is ready
  }
}

// Helper function to generate store URLs
function getStoreUrl(store, product) {
  const productQuery = encodeURIComponent(`${product.brand} ${product.product}`);
  const storeUrls = {
    'Sephora': `https://www.sephora.com/search?keyword=${productQuery}`,
    'Ulta': `https://www.ulta.com/search?query=${productQuery}`,
    'Amazon': `https://www.amazon.com/s?k=${productQuery}`,
    'Target': `https://www.target.com/s?searchTerm=${productQuery}`,
    'CVS': `https://www.cvs.com/shop/personal-care/cosmetics?searchTerm=${productQuery}`,
    'Walgreens': `https://www.walgreens.com/search/results.jsp?Ntt=${productQuery}`,
    'Nordstrom': `https://www.nordstrom.com/sr?keyword=${productQuery}`,
    'Macy\'s': `https://www.macys.com/shop/featured/${productQuery}`,
    'Glossier.com': 'https://www.glossier.com/products/stretch-concealer',
    'RareBeauty.com': 'https://www.rarebeauty.com/products/liquid-touch-weightless-concealer',
    'NARS.com': 'https://www.narscosmetics.com/radiant-creamy-concealer',
    'TomFord.com': 'https://www.tomford.com/concealing-pen/',
    'LaMer.com': 'https://www.cremedelamer.com/product/15352/45733/makeup/face/concealer/the-concealer',
    'EsteeLauder.com': 'https://www.esteelauder.com/product/631/22690/Product-Catalog/Makeup/Face/Concealers/Double-Wear/Stay-in-Place-Flawless-Wear-Concealer',
    'ELF.com': 'https://www.elfcosmetics.com/hd-lifting-concealer/300170.html',
    'MUFE.com': 'https://www.makeupforever.com/us/en-us/make-up/face/concealer/full-cover-concealer-FC40000.html'
  };
  return storeUrls[store] || `https://www.google.com/search?q=${productQuery}+${store}`;
}

// AI Agent functionality
function initializeAIAgent() {
  const aiAgentHtml = `
    <div id="ai-agent-section" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); margin: 30px 0; padding: 25px; border-radius: 15px; border: 2px solid #5a6ff0; box-shadow: 0 8px 32px rgba(0,0,0,0.1);">
      <div style="text-align: center; margin-bottom: 20px;">
        <div style="background: rgba(255,255,255,0.2); display: inline-block; padding: 12px 20px; border-radius: 25px; margin-bottom: 15px;">
          <h3 style="color: white; margin: 0; display: flex; align-items: center; justify-content: center;">
            <span style="font-size: 1.5em; margin-right: 10px;">🤖</span>
            AI Skincare Assistant
          </h3>
        </div>
        <p style="color: rgba(255,255,255,0.9); margin: 0; font-size: 1.1em;">
          Got questions about your skin analysis? I'm here to help! 💫
        </p>
      </div>
      
      <div id="ai-chat-container" style="background: rgba(255,255,255,0.95); border-radius: 12px; padding: 20px; min-height: 200px; max-height: 400px; overflow-y: auto; margin-bottom: 20px;">
        <div id="ai-messages" style="min-height: 150px;">
          <div class="ai-message" style="margin-bottom: 15px;">
            <div style="background: #e3f2fd; padding: 10px 15px; border-radius: 18px; border-bottom-left-radius: 5px; display: inline-block; max-width: 80%;">
              <strong style="color: #1976d2;">AI Assistant:</strong> Hi! I've analyzed your skin and I'm here to answer any follow-up questions. What would you like to know more about? 😊
            </div>
          </div>
        </div>
      </div>
      
      <div class="quick-questions" style="margin-bottom: 15px;">
        <div style="color: white; margin-bottom: 10px; font-weight: bold;">💭 Quick Questions:</div>
        <div style="display: flex; flex-wrap: wrap; gap: 8px;">
          ${getQuickQuestions().map(question => 
            `<button class="quick-question-btn" onclick="askQuickQuestion('${question}')" 
             style="background: rgba(255,255,255,0.2); color: white; border: 1px solid rgba(255,255,255,0.3); padding: 8px 12px; border-radius: 20px; cursor: pointer; font-size: 0.9em; transition: all 0.3s ease;">
             ${question}
            </button>`
          ).join('')}
        </div>
      </div>
      
      <div style="display: flex; gap: 10px;">
        <input type="text" id="ai-question-input" placeholder="Ask me anything about your skin analysis..." 
               style="flex: 1; padding: 12px 18px; border: none; border-radius: 25px; font-size: 1em; box-shadow: inset 0 2px 4px rgba(0,0,0,0.1);"
               onkeypress="handleAIInputKeypress(event)">
        <button onclick="askAIQuestion()" 
                style="background: #ff6b6b; color: white; border: none; padding: 12px 20px; border-radius: 25px; cursor: pointer; font-weight: bold; font-size: 1em; transition: background 0.3s ease;">
          Ask 🚀
        </button>
      </div>
    </div>
  `;
  
  // Add AI agent to the page
  respDiv.insertAdjacentHTML('afterend', aiAgentHtml);
  
  // Add CSS animations for typing dots
  const style = document.createElement('style');
  style.textContent = `
    @keyframes blink {
      0%, 50% { opacity: 1; }
      51%, 100% { opacity: 0; }
    }
    .quick-question-btn:hover {
      background: rgba(255,255,255,0.3) !important;
      transform: translateY(-2px) !important;
    }
  `;
  document.head.appendChild(style);
}

// Generate contextual quick questions based on analysis results
function getQuickQuestions() {
  const questions = [
    "How long will it take to see improvement?",
    "What's my daily skincare routine?", 
    "Which product should I buy first?",
    "How do I prevent future dark spots?",
    "What causes these dark spots?",
    "Can I use makeup while treating spots?",
    "Are there natural alternatives?",
    "How often should I re-analyze my skin?"
  ];
  return questions;
}

// Handle AI question input
function handleAIInputKeypress(event) {
  if (event.key === 'Enter') {
    askAIQuestion();
  }
}

// Process AI questions
function askAIQuestion() {
  const input = document.getElementById('ai-question-input');
  const question = input.value.trim();
  if (!question) return;
  
  addMessageToChat(question, 'user');
  input.value = '';
  
  // Show typing indicator
  showTypingIndicator();
  
  // Simulate AI response after a delay
  setTimeout(() => {
    hideTypingIndicator();
    const response = generateAIResponse(question);
    addMessageToChat(response, 'ai');
  }, 1500 + Math.random() * 1000);
}

// Quick question handler
function askQuickQuestion(question) {
  document.getElementById('ai-question-input').value = question;
  askAIQuestion();
}

// Add message to chat
function addMessageToChat(message, sender) {
  const messagesContainer = document.getElementById('ai-messages');
  const messageDiv = document.createElement('div');
  messageDiv.className = sender === 'user' ? 'user-message' : 'ai-message';
  messageDiv.style.marginBottom = '15px';
  
  if (sender === 'user') {
    messageDiv.innerHTML = `
      <div style="text-align: right;">
        <div style="background: #667eea; color: white; padding: 10px 15px; border-radius: 18px; border-bottom-right-radius: 5px; display: inline-block; max-width: 80%;">
          <strong>You:</strong> ${message}
        </div>
      </div>
    `;
  } else {
    messageDiv.innerHTML = `
      <div style="background: #e3f2fd; padding: 10px 15px; border-radius: 18px; border-bottom-left-radius: 5px; display: inline-block; max-width: 80%;">
        <strong style="color: #1976d2;">AI Assistant:</strong> ${message}
      </div>
    `;
  }
  
  messagesContainer.appendChild(messageDiv);
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Show typing indicator
function showTypingIndicator() {
  const messagesContainer = document.getElementById('ai-messages');
  const typingDiv = document.createElement('div');
  typingDiv.id = 'typing-indicator';
  typingDiv.innerHTML = `
    <div style="background: #f0f0f0; padding: 10px 15px; border-radius: 18px; border-bottom-left-radius: 5px; display: inline-block;">
      <div style="display: flex; gap: 4px; align-items: center;">
        <span style="color: #666;">AI is thinking</span>
        <div class="typing-dots">
          <span style="animation: blink 1.4s infinite both; animation-delay: 0s;">.</span>
          <span style="animation: blink 1.4s infinite both; animation-delay: 0.2s;">.</span>
          <span style="animation: blink 1.4s infinite both; animation-delay: 0.4s;">.</span>
        </div>
      </div>
    </div>
  `;
  messagesContainer.appendChild(typingDiv);
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Hide typing indicator
function hideTypingIndicator() {
  const indicator = document.getElementById('typing-indicator');
  if (indicator) indicator.remove();
}

// Generate AI responses based on questions
function generateAIResponse(question) {
  const responses = {
    "how long": "Based on your analysis, you can expect to see initial improvements in 2-4 weeks with consistent care. Significant changes typically occur after 6-8 weeks of following the recommended routine. Remember, patience and consistency are key! 🌟",
    
    "routine": "Here's your personalized daily routine: 🌅 **Morning:** Gentle cleanser → Vitamin C serum → Moisturizer → SPF 30+ (MOST IMPORTANT!) 🌙 **Evening:** Cleanser → Treatment serum → Moisturizer. Start slow with active ingredients! 💫",
    
    "buy first": "Start with a good cleanser and SPF - these are your foundation! Then add a targeted treatment serum for your specific concerns. The products I recommended are prioritized by your skin's needs. Budget-friendly options work great too! 💝",
    
    "prevent": "Prevention is the best treatment! 🛡️ Use SPF 30+ daily (even indoors!), avoid picking at skin, wear sunglasses, use gentle skincare, and maintain a consistent routine. Your future self will thank you! ☀️",
    
    "causes": "Dark spots typically form from sun damage, acne scarring, hormonal changes, or skin inflammation. The good news? They're very treatable with the right approach and patience! Your analysis shows specific areas that need attention. 🔍",
    
    "makeup": "Absolutely! You can wear makeup while treating dark spots. Use the concealers I recommended, and always apply SPF underneath. Just make sure to remove makeup gently each night and stick to your treatment routine! 💄✨",
    
    "natural": "Yes! Natural options include vitamin C (from citrus), niacinamide, kojic acid, and gentle exfoliation with fruit enzymes. However, clinical products often work faster and more effectively. A combination approach works well! 🌿",
    
    "re-analyze": "I recommend re-analyzing your skin every 4-6 weeks to track progress! This helps adjust your routine and see how your skin is responding to treatments. Take photos for comparison - you'll be amazed by the progress! 📸"
  };
  
  const lowerQuestion = question.toLowerCase();
  
  for (const [key, response] of Object.entries(responses)) {
    if (lowerQuestion.includes(key)) {
      return response;
    }
  }
  
  // Default response
  return "That's a great question! Based on your skin analysis, I recommend following the personalized routine and product recommendations I've provided. For specific concerns, consider consulting with a dermatologist. Your skin journey is unique, and I'm here to help guide you! 🌟✨";
}

function clearAnalysis() {
  ctx.clearRect(0, 0, overlay.width, overlay.height);
  respDiv.innerHTML = '<div>Analysis cleared. Ready for new analysis.</div>';
}

// Real-time tracking functions
async function startRealTimeTracking() {
  if (isTracking) return;
  
  // Check if video is ready
  if (!video.videoWidth || !video.videoHeight || video.readyState < 2) {
    respDiv.innerHTML = '<div style="color: #dc3545;"><strong>⚠️ Camera not ready!</strong><br>Please wait for the camera to fully load before starting tracking.</div>';
    return;
  }
  
  // Initialize tracking session on server
  try {
    const initResponse = await fetch("/api/start_realtime_tracking", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({})
    });
    
    if (!initResponse.ok) {
      console.warn("Failed to initialize tracking session");
    }
  } catch (error) {
    console.warn("Error initializing tracking session:", error);
  }
  
  isTracking = true;
  analyzeBtn.style.display = 'none';
  
  // Add tracking controls to the DOM if they don't exist
  if (!document.getElementById('stopTrackingBtn')) {
    const trackingControls = document.createElement('div');
    trackingControls.innerHTML = `
      <button id="stopTrackingBtn" class="analysis-btn" style="background-color: #dc3545;">Stop Tracking</button>
      <div id="trackingStatus" style="margin-top: 10px; font-size: 14px; color: #666;">
        🔍 Real-time high-contrast face tracking active...
      </div>
    `;
    document.querySelector('.controls').appendChild(trackingControls);
    
    document.getElementById('stopTrackingBtn').addEventListener('click', stopRealTimeTracking);
  }
  
  document.getElementById('stopTrackingBtn').style.display = 'inline-block';
  document.getElementById('trackingStatus').style.display = 'block';
  
  // Start continuous tracking with optimized frame rate
  trackingInterval = setInterval(async () => {
    if (!isTracking) return;
    
    const currentTime = Date.now();
    
    // Skip frames for better performance (only analyze every 3rd frame)
    frameSkipCounter++;
    if (frameSkipCounter % 3 !== 0 && currentTime - lastTrackingTime < 800) {
      // Draw cached spots to maintain smooth visualization
      if (cachedSpots.length > 0) {
        drawCachedSpots();
      }
      return;
    }
    
    if (currentTime - lastTrackingTime < 400) return; // Minimum 400ms between API calls
    
    lastTrackingTime = currentTime;
    await performRealTimeAnalysis();
  }, 100); // Check every 100ms but skip frames as needed
  
  respDiv.innerHTML = '<div style="color: #28a745;"><strong>🎯 High-contrast real-time tracking started!</strong><br>Only significant dark spots will be tracked as your face moves.</div>';
}

async function stopRealTimeTracking() {
  isTracking = false;
  
  if (trackingInterval) {
    clearInterval(trackingInterval);
    trackingInterval = null;
  }
  
  analyzeBtn.style.display = 'inline-block';
  
  const stopBtn = document.getElementById('stopTrackingBtn');
  const trackingStatus = document.getElementById('trackingStatus');
  
  if (stopBtn) stopBtn.style.display = 'none';
  if (trackingStatus) trackingStatus.style.display = 'none';
  
  ctx.clearRect(0, 0, overlay.width, overlay.height);
  
  // Show processing message
  respDiv.innerHTML = '<div style="color: #007bff;"><strong>🔄 Processing multi-angle data and generating comprehensive analysis...</strong></div>';
  
  try {
    // Call the new comprehensive analysis endpoint
    const response = await fetch("/api/stop_realtime_tracking", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({})
    });

    const result = await response.json();

    if (!result.success) {
      respDiv.innerHTML = `<div style="color: red;">Error: ${result.message}</div>`;
      return;
    }

    // Display comprehensive analysis results
    displayComprehensiveAnalysis(result.final_analysis);

  } catch (error) {
    respDiv.innerHTML = '<div style="color: #dc3545;"><strong>🛑 Error processing tracking session.</strong><br>Try analyzing face manually.</div>';
    console.error('Stop tracking error:', error);
  }
}

async function performRealTimeAnalysis() {
  try {
    const imageData = await captureImage();
    
    // Skip analysis if image capture failed
    if (!imageData) {
      console.warn("Skipping real-time analysis - no image data");
      return;
    }
    
    const response = await fetch("/api/analyze_face_realtime", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image: imageData })
    });

    const result = await response.json();

    if (result.error) {
      console.warn("Real-time analysis error:", result.error);
      return;
    }

    // Cache the results for smooth visualization
    cachedSpots = result.spots || [];
    facePosition = result.faces && result.faces.length > 0 ? result.faces[0] : null;

    // Draw the updated analysis
    drawRealTimeAnalysis(result);

  } catch (error) {
    console.warn("Real-time analysis failed:", error);
  }
}

function drawCachedSpots() {
  if (!cachedSpots.length) return;
  
  // Clear and redraw with cached data
  ctx.clearRect(0, 0, overlay.width, overlay.height);
  
  // Draw face boundary if available
  if (facePosition) {
    ctx.strokeStyle = "rgba(0, 255, 0, 0.4)";
    ctx.lineWidth = 1;
    ctx.strokeRect(facePosition.x, facePosition.y, facePosition.width, facePosition.height);
  }
  
  // Draw cached spots
  drawSpotsOptimized(cachedSpots);
}

function drawRealTimeAnalysis(result) {
  // Clear previous drawings
  ctx.clearRect(0, 0, overlay.width, overlay.height);

  // Draw face boundary (lighter for real-time)
  if (result.faces && result.faces.length > 0) {
    const face = result.faces[0];
    ctx.strokeStyle = "rgba(0, 255, 0, 0.6)";
    ctx.lineWidth = 1;
    ctx.strokeRect(face.x, face.y, face.width, face.height);
  }

  // Draw spots
  if (result.spots && result.spots.length > 0) {
    drawSpotsOptimized(result.spots);
    
    // Update tracking status with session information
    const trackingStatus = document.getElementById('trackingStatus');
    if (trackingStatus) {
      const sessionInfo = result.session_info || {};
      const debugInfo = result.debug_info || {};
      const framesAnalyzed = sessionInfo.frames_analyzed || 0;
      const anglesCapture = sessionInfo.angles_captured || 0;
      
      if (result.spots && result.spots.length > 0) {
        trackingStatus.innerHTML = `🔍 Tracking ${result.spots.length} spot(s) | Frame: ${framesAnalyzed} | Angles: ${anglesCapture} | Contours: ${debugInfo.total_contours_found || 0}`;
      } else {
        trackingStatus.innerHTML = `🔍 Frame: ${framesAnalyzed} | Angles: ${anglesCapture} | Contours: ${debugInfo.total_contours_found || 0} - No spots detected`;
      }
    }
  } else {
    const trackingStatus = document.getElementById('trackingStatus');
    if (trackingStatus) {
      trackingStatus.innerHTML = `� Real-time skin quality analysis active - move your face to capture different angles`;
    }
  }
  
  // Update real-time contrast analysis instead of spot distribution
  updateRealTimeContrastAnalysis(result);
}

function updateRealTimeContrastAnalysis(result) {
  console.log('DEBUG: updateRealTimeContrastAnalysis called with:', result);
  console.log('DEBUG: analysis_type:', result.analysis_type);
  console.log('DEBUG: contrast_analysis:', result.contrast_analysis);
  
  // Find or create the contrast analysis display
  let contrastDiv = document.getElementById('realTimeContrastAnalysis');
  if (!contrastDiv) {
    // Create the contrast analysis display if it doesn't exist
    contrastDiv = document.createElement('div');
    contrastDiv.id = 'realTimeContrastAnalysis';
    contrastDiv.style.cssText = 'position: fixed; top: 10px; right: 10px; background: rgba(0,0,0,0.9); color: white; padding: 15px; border-radius: 12px; font-family: "Segoe UI", Arial, sans-serif; font-size: 13px; z-index: 1000; max-width: 320px; box-shadow: 0 4px 20px rgba(0,0,0,0.3);';
    document.body.appendChild(contrastDiv);
  }
  
  const currentTime = new Date().toLocaleTimeString();
  
  // Extract contrast analysis data
  const contrastAnalysis = result.contrast_analysis;
  const regionalQuality = result.regional_quality;
  const sessionInfo = result.session_info;
  
  if (contrastAnalysis && contrastAnalysis.regional_analysis) {
    const overallQuality = contrastAnalysis.overall_metrics?.overall_skin_quality ?? 0;
    const regions = contrastAnalysis.regional_analysis;
    
    let regionHTML = '';
    Object.entries(regions).forEach(([regionName, regionData]) => {
      const quality = Math.round(regionData.quality_score);
      const uniformity = Math.round(regionData.uniformity_score);
      const smoothness = Math.round(regionData.smoothness_score);
      
      // Color code based on quality
      let qualityColor = '#ff4444'; // Red for poor
      if (quality >= 80) qualityColor = '#44ff44'; // Green for excellent
      else if (quality >= 60) qualityColor = '#ffff44'; // Yellow for good
      else if (quality >= 40) qualityColor = '#ff8844'; // Orange for moderate
      
      const displayName = regionName.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase());
      
      regionHTML += `
        <div style="display: grid; grid-template-columns: 1fr 40px 40px 40px; gap: 5px; align-items: center; padding: 3px 0; border-bottom: 1px solid #333;">
          <span style="font-weight: 500;">${displayName}:</span>
          <span style="color: ${qualityColor}; font-weight: bold; text-align: center;">${quality}</span>
          <span style="color: #88ccff; text-align: center; font-size: 11px;">${uniformity}</span>
          <span style="color: #ffcc88; text-align: center; font-size: 11px;">${smoothness}</span>
        </div>
      `;
    });
    
    // Overall assessment color
    let overallColor = '#ff4444';
    if (overallQuality >= 80) overallColor = '#44ff44';
    else if (overallQuality >= 60) overallColor = '#ffff44';
    else if (overallQuality >= 40) overallColor = '#ff8844';
    
    contrastDiv.innerHTML = `
      <h4 style="margin: 0 0 12px 0; color: #00ff88; display: flex; align-items: center;">
        <span style="margin-right: 8px;">🔬</span> Skin Quality Analysis
      </h4>
      
      <div style="text-align: center; background: rgba(255,255,255,0.1); padding: 8px; border-radius: 6px; margin-bottom: 12px;">
        <div style="color: ${overallColor}; font-size: 18px; font-weight: bold;">
          ${Math.round(overallQuality)}/100
        </div>
        <div style="color: #cccccc; font-size: 11px;">Overall Score</div>
      </div>
      
      <div style="display: grid; grid-template-columns: 1fr 40px 40px 40px; gap: 5px; font-size: 10px; color: #999; text-align: center; margin-bottom: 8px;">
        <span>Region</span>
        <span>Quality</span>
        <span>Uniform</span>
        <span>Smooth</span>
      </div>
      
      ${regionHTML}
      
      <div style="margin-top: 12px; padding-top: 8px; border-top: 1px solid #444; text-align: center;">
        <div style="color: #88ff88; font-size: 12px; margin-bottom: 4px;">
          <strong>Best Region:</strong> ${contrastAnalysis.overall_metrics?.most_uniform_region?.replace('_', ' ') ?? 'N/A'}
        </div>
        <div style="color: #ffaa44; font-size: 12px; margin-bottom: 8px;">
          <strong>Needs Attention:</strong> ${contrastAnalysis.overall_metrics?.max_contrast_region?.replace('_', ' ') ?? 'N/A'}
        </div>
        <div style="color: #cccccc; font-size: 11px;">
          Frame ${sessionInfo?.frame_number ?? 0} | ${currentTime}
        </div>
      </div>
    `;
  } else {
    console.log('DEBUG: No contrast_analysis found in result');
    contrastDiv.innerHTML = `
      <h4 style="margin: 0 0 10px 0; color: #ff4444;">� Skin Quality Analysis</h4>
      <div style="color: #ff6666;">No contrast analysis data available</div>
      <div style="color: #yellow; font-size: 10px; margin-top: 5px;">
        Analysis type: ${result.analysis_type ?? 'unknown'}<br>
        Updated: ${currentTime}
      </div>
    `;
  }
}

function drawSpotsOptimized(spots) {
  // Clear the canvas
  ctx.clearRect(0, 0, overlay.width, overlay.height);
  
  // Draw detailed facial region boundaries if we have face position
  if (facePosition) {
    drawFacialRegions(facePosition);
  }
  
  if (!spots.length) return;
  
  // Draw spots with enhanced region-based visualization
  spots.forEach((spot, index) => {
    drawRegionalSpot(spot, index);
  });
  
  // Add comprehensive tracking indicator
  if (spots.length > 0) {
    drawTrackingInfo(spots);
  }
}

function drawFacialRegions(face) {
  const { x, y, width: w, height: h } = face;
  
  // Define facial regions with precise boundaries - Enhanced forehead visibility
  const regions = {
    forehead: { x: x + w * 0.15, y: y, width: w * 0.7, height: h * 0.25, color: 'rgba(0, 255, 255, 0.5)' },
    leftEye: { x: x + w * 0.15, y: y + h * 0.2, width: w * 0.25, height: h * 0.15, color: 'rgba(255, 255, 0, 0.4)' },
    rightEye: { x: x + w * 0.6, y: y + h * 0.2, width: w * 0.25, height: h * 0.15, color: 'rgba(255, 255, 0, 0.4)' },
    underLeftEye: { x: x + w * 0.15, y: y + h * 0.35, width: w * 0.25, height: h * 0.1, color: 'rgba(255, 192, 203, 0.4)' },
    underRightEye: { x: x + w * 0.6, y: y + h * 0.35, width: w * 0.25, height: h * 0.1, color: 'rgba(255, 192, 203, 0.4)' },
    leftCheek: { x: x + w * 0.05, y: y + h * 0.4, width: w * 0.3, height: h * 0.3, color: 'rgba(0, 255, 0, 0.3)' },
    rightCheek: { x: x + w * 0.65, y: y + h * 0.4, width: w * 0.3, height: h * 0.3, color: 'rgba(0, 255, 0, 0.3)' },
    chin: { x: x + w * 0.3, y: y + h * 0.75, width: w * 0.4, height: h * 0.25, color: 'rgba(128, 0, 128, 0.3)' },
    jawlineLeft: { x: x, y: y + h * 0.6, width: w * 0.25, height: h * 0.25, color: 'rgba(255, 165, 0, 0.3)' },
    jawlineRight: { x: x + w * 0.75, y: y + h * 0.6, width: w * 0.25, height: h * 0.25, color: 'rgba(255, 165, 0, 0.3)' }
  };
  
  // Draw main face boundary
  ctx.strokeStyle = "rgba(0, 255, 0, 0.8)";
  ctx.lineWidth = 2;
  ctx.setLineDash([8, 4]);
  ctx.strokeRect(x, y, w, h);
  
  // Add face tracking label
  ctx.fillStyle = "rgba(0, 255, 0, 0.9)";
  ctx.font = "bold 12px Arial";
  ctx.fillText("🎯 Face Tracked", x, y - 8);
  
  // Draw individual region boundaries
  ctx.setLineDash([3, 2]);
  ctx.lineWidth = 1;
  
  Object.entries(regions).forEach(([regionName, region]) => {
    ctx.strokeStyle = region.color.replace('0.4', '0.8').replace('0.3', '0.8');
    ctx.fillStyle = region.color;
    ctx.fillRect(region.x, region.y, region.width, region.height);
    ctx.strokeRect(region.x, region.y, region.width, region.height);
    
    // Add region labels for key areas - Enhanced forehead visibility
    if (['leftCheek', 'rightCheek', 'chin', 'forehead'].includes(regionName)) {
      ctx.fillStyle = "rgba(255, 255, 255, 0.9)";
      ctx.font = "bold 8px Arial";
      const labelMap = {
        leftCheek: 'L.Cheek',
        rightCheek: 'R.Cheek',
        chin: 'Chin',
        forehead: '🏁FOREHEAD'  // Special emoji for enhanced visibility
      };
      ctx.fillText(labelMap[regionName] || regionName, region.x + 2, region.y + 10);
    }
  });
  
  ctx.setLineDash([]);
}

function drawRegionalSpot(spot, index) {
  const centerX = spot.x + spot.width / 2;
  const centerY = spot.y + spot.height / 2;
  const radius = Math.max(spot.width, spot.height) / 2 + 6;
  const intensity = spot.contrast_ratio || 0.15;
  const region = spot.facial_region || 'unknown';
  
  // Color coding by facial region - Enhanced forehead visibility
  const regionColors = {
    'left_cheek': 'rgba(255, 0, 0, 0.8)',
    'right_cheek': 'rgba(255, 0, 0, 0.8)',
    'chin': 'rgba(255, 100, 0, 0.8)',
    'forehead': 'rgba(0, 204, 255, 0.8)',  // Enhanced cyan for better visibility
    'under_left_eye': 'rgba(255, 0, 255, 0.8)',
    'under_right_eye': 'rgba(255, 0, 255, 0.8)',
    'jawline_left': 'rgba(255, 150, 0, 0.8)',
    'jawline_right': 'rgba(255, 150, 0, 0.8)',
    'unknown_region': 'rgba(255, 0, 0, 0.6)'
  };
  
  const spotColor = regionColors[region] || 'rgba(255, 0, 0, 0.6)';
  const fillColor = spotColor.replace('0.8', '0.15').replace('0.6', '0.15');
  
  // Main spot circle
  ctx.strokeStyle = spotColor;
  ctx.fillStyle = fillColor;
  ctx.lineWidth = 2;
  
  ctx.beginPath();
  ctx.arc(centerX, centerY, radius, 0, 2 * Math.PI);
  ctx.stroke();
  ctx.fill();
  
  // Spot number label
  ctx.fillStyle = "rgba(255, 255, 255, 0.95)";
  ctx.font = "bold 10px Arial";
  ctx.fillText((index + 1).toString(), centerX - 4, centerY + 3);
  
  // Intensity indicator
  if (intensity > 0.2) {
    ctx.fillStyle = `rgba(255, ${255 - intensity * 200}, 0, 0.8)`;
    ctx.beginPath();
    ctx.arc(centerX + radius - 2, centerY - radius + 2, 3, 0, 2 * Math.PI);
    ctx.fill();
  }
  
  // Region indicator
  ctx.fillStyle = "rgba(255, 255, 255, 0.7)";
  ctx.font = "6px Arial";
  const regionLabel = region.replace('_', '.').substring(0, 5);
  ctx.fillText(regionLabel, centerX - 8, centerY + radius + 8);
}

function drawTrackingInfo(spots) {
  // Group spots by region for display
  const regionCounts = {};
  spots.forEach(spot => {
    const region = spot.facial_region || 'unknown';
    regionCounts[region] = (regionCounts[region] || 0) + 1;
  });
  
  // Display region summary
  ctx.fillStyle = "rgba(0, 0, 0, 0.7)";
  ctx.fillRect(10, overlay.height - 80, 200, 70);
  
  ctx.fillStyle = "rgba(255, 255, 255, 0.95)";
  ctx.font = "bold 11px Arial";
  ctx.fillText(`🎯 ${spots.length} Spots Detected`, 15, overlay.height - 65);
  
  ctx.font = "9px Arial";
  let yOffset = 50;
  Object.entries(regionCounts).forEach(([region, count]) => {
    const displayRegion = region.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase());
    ctx.fillText(`${displayRegion}: ${count}`, 15, overlay.height - yOffset);
    yOffset -= 12;
  });
}

// Display comprehensive multi-angle analysis results
function displayComprehensiveAnalysis(analysis) {
  try {
    console.log('DEBUG: displayComprehensiveAnalysis called with:', analysis);
    
    if (!analysis) {
      console.error('DEBUG: No analysis data provided');
      respDiv.innerHTML = '<div style="color: red;">No analysis data received</div>';
      return;
    }
    
    const sessionSummary = analysis.session_summary || {};
    const aggregatedSpots = analysis.aggregated_spots || {};
    const recommendations = analysis.concealer_recommendations || {};
    const skinAnalysis = analysis.skin_analysis || {};
    const coverageMap = analysis.coverage_map || {};
    
    console.log('DEBUG: Analysis components extracted:', {
      sessionSummary, aggregatedSpots, recommendations, skinAnalysis, coverageMap
    });
    
    let html = `
      <div class="comprehensive-analysis">
        <h3 style="color: #28a745; margin-bottom: 15px;">📊 Comprehensive Face Analysis Complete</h3>
        
        <div class="session-summary" style="background: #f8f9fa; padding: 15px; border-radius: 8px; margin-bottom: 20px;">
          <h4 style="margin-bottom: 10px;">Session Summary</h4>
          <div style="display: flex; gap: 20px; align-items: flex-start;">
            <div style="flex: 1;">
              <p><strong>Frames Analyzed:</strong> ${sessionSummary.total_frames_analyzed || 0}</p>
              <p><strong>Angles Captured:</strong> ${sessionSummary.angles_captured || 0}</p>
              <p><strong>Unique Spots Detected:</strong> ${sessionSummary.total_spots_detected || 0}</p>
            </div>
            <div style="flex: 1;">
              ${sessionSummary.face_image_summary ? createFaceImageDisplay(sessionSummary.face_image_summary) : ''}
            </div>
          </div>
        </div>
    `;

    console.log('DEBUG: Basic HTML constructed');

    // Skin tone analysis
    if (skinAnalysis && skinAnalysis.rgb) {
      console.log('DEBUG: Adding skin analysis section');
      html += `
        <div class="skin-analysis" style="background: #fff3cd; padding: 15px; border-radius: 8px; margin-bottom: 20px;">
          <h4 style="margin-bottom: 10px;">🎨 Improved Skin Tone Analysis</h4>
          <div style="display: flex; align-items: center; gap: 15px;">
            <div style="width: 40px; height: 40px; background-color: ${skinAnalysis.hex || '#cccccc'}; border-radius: 50%; border: 2px solid #ddd;"></div>
            <div>
              <p><strong>Tone:</strong> ${skinAnalysis.category || 'Unknown'} (${skinAnalysis.tone_detail || 'N/A'})</p>
              <p><strong>Undertone:</strong> ${skinAnalysis.undertone_name || 'Unknown'}</p>
              <p><strong>Confidence:</strong> ${Math.round(skinAnalysis.analysis_confidence || 0)}%</p>
              <p><strong>Samples:</strong> ${skinAnalysis.sample_count || 0} from different angles</p>
            </div>
          </div>
        </div>
      `;
    }

    console.log('DEBUG: Skin analysis section completed');

    // Coverage map
    if (coverageMap && coverageMap.regions) {
      console.log('DEBUG: Adding coverage map section');
      const regions = coverageMap.regions;
      const totalSpots = coverageMap.total_spots || 0;
    
    html += `
      <div class="coverage-map" style="background: #e7f3ff; padding: 15px; border-radius: 8px; margin-bottom: 20px;">
        <h4 style="margin-bottom: 10px;">🗺️ Spot Distribution Map</h4>
        <div class="region-grid" style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; text-align: center;">
          <div style="grid-column: 2;"><strong>Forehead:</strong> ${regions.forehead}</div>
          <div><strong>Left Cheek:</strong> ${regions.left_cheek}</div>
          <div><strong>Nose:</strong> ${regions.nose}</div>
          <div><strong>Right Cheek:</strong> ${regions.right_cheek}</div>
          <div style="grid-column: 1/4;"><strong>Chin:</strong> ${regions.chin}</div>
        </div>
        <p style="text-align: center; margin-top: 10px;"><strong>Total Spots:</strong> ${totalSpots}</p>
      </div>
    `;
  }

  // Concealer recommendations
  if (recommendations.primary_concealer) {
    html += `
      <div class="concealer-recommendations" style="background: #f0f8ff; padding: 15px; border-radius: 8px; margin-bottom: 20px;">
        <h4 style="margin-bottom: 15px;">💄 Personalized Concealer Recommendations</h4>
    `;

    // Primary concealer
    const primaryConcealer = recommendations.primary_concealer;
    html += `
      <div class="primary-concealer" style="border: 2px solid #007bff; padding: 10px; border-radius: 6px; margin-bottom: 15px;">
        <h5 style="color: #007bff; margin-bottom: 8px;">Primary Concealer</h5>
        <p><strong>${primaryConcealer.brand} ${primaryConcealer.product}</strong></p>
        <p><strong>Shade:</strong> ${primaryConcealer.shade}</p>
        <p><strong>Why this works:</strong> ${primaryConcealer.reason}</p>
      </div>
    `;

    // Targeted recommendations
    if (recommendations.targeted_recommendations && recommendations.targeted_recommendations.length > 0) {
      html += `<h5 style="margin: 15px 0 10px 0;">Targeted Coverage Strategy:</h5>`;
      
      recommendations.targeted_recommendations.forEach(rec => {
        const priorityColor = rec.priority === 'high' ? '#dc3545' : 
                            rec.priority === 'medium' ? '#ffc107' : '#28a745';
        
        html += `
          <div class="targeted-rec" style="border-left: 4px solid ${priorityColor}; padding: 10px; margin: 10px 0; background: #f8f9fa;">
            <h6 style="color: ${priorityColor}; margin-bottom: 5px;">${rec.priority.toUpperCase()} Priority (${rec.spot_count} spots)</h6>
            <p><strong>Product:</strong> ${rec.concealer.brand} ${rec.concealer.product}</p>
            <p><strong>Shade:</strong> ${rec.concealer.shade}</p>
            <p><strong>Technique:</strong> ${rec.technique}</p>
          </div>
        `;
      });
    }

    // Application strategy
    if (recommendations.application_strategy && recommendations.application_strategy.length > 0) {
      html += `
        <div class="application-strategy" style="background: #f9f9f9; padding: 10px; border-radius: 6px; margin-top: 15px;">
          <h5 style="margin-bottom: 10px;">📝 Step-by-Step Application</h5>
          <ol style="margin: 0; padding-left: 20px;">
      `;
      
      recommendations.application_strategy.forEach(step => {
        html += `<li style="margin-bottom: 5px;">${step}</li>`;
      });
      
      html += `</ol></div>`;
    }

    html += `</div>`; // Close concealer-recommendations
  }

  // Spot visualization on canvas if we have spots
  if (aggregatedSpots.unique_spots && aggregatedSpots.unique_spots.length > 0) {
    drawAggregatedSpots(aggregatedSpots.unique_spots);
    
    html += `
      <div class="spot-details" style="background: #ffe6e6; padding: 15px; border-radius: 8px;">
        <h4 style="margin-bottom: 10px;">🎯 Detected Spots Details</h4>
        <p><strong>${aggregatedSpots.unique_spots.length} unique spots</strong> identified from <strong>${aggregatedSpots.total_angles} different angles</strong></p>
        <p><em>Spots are highlighted on your face above</em></p>
      </div>
    `;
  }

  // Add interactive chatbot with follow-up recommendations
  html += createFollowUpChatbot(analysis);

  html += `</div>`;
  
  console.log('DEBUG: Final HTML constructed successfully');
  respDiv.innerHTML = html;
  
  // Initialize chatbot functionality
  initializeChatbot();
  
  } catch (error) {
    console.error('DEBUG: Error in displayComprehensiveAnalysis:', error);
    respDiv.innerHTML = `<div style="color: red;"><strong>Error displaying analysis:</strong><br>${error.message}</div>`;
  }
}

// Create face image display with detected spots from all regions
function createFaceImageDisplay(faceImageSummary) {
  if (!faceImageSummary) return '';
  
  const face = faceImageSummary.face_bounds;
  const spots = faceImageSummary.spots_coordinates || [];
  const anglesAnalyzed = faceImageSummary.angles_analyzed || 0;
  const totalDetections = faceImageSummary.total_detections || 0;
  
  // Group spots by facial region for better organization
  const regionGroups = {};
  spots.forEach(spot => {
    const region = spot.facial_region || 'unknown';
    if (!regionGroups[region]) regionGroups[region] = [];
    regionGroups[region].push(spot);
  });
  
  // Create before/after comparison with regional analysis
  let faceDisplay = `
    <div class="makeup-transformation" style="display: flex; gap: 15px; align-items: center;">
      
      <!-- BEFORE: Regional Analysis -->
      <div class="face-analysis-before" style="position: relative; width: 140px; height: 120px; border: 2px solid #dc3545; border-radius: 12px; background: linear-gradient(145deg, #fff5f5, #ffe6e6); overflow: hidden;">
        <div style="position: absolute; top: 5px; left: 50%; transform: translateX(-50%); font-weight: bold; font-size: 10px; color: #dc3545; background: white; padding: 2px 8px; border-radius: 10px;">REGIONAL ANALYSIS</div>
        
        <!-- Face representation with regional boundaries -->
        <div style="position: absolute; top: 20px; left: 15px; width: 110px; height: 80px; border: 2px solid #28a745; border-radius: 12px; background: rgba(255, 220, 177, 0.3);">
          
          <!-- Regional spots overlay with color coding -->`;
  
  // Add spots with regional color coding - Enhanced forehead visibility
  const regionColors = {
    'left_cheek': '#ff4444',
    'right_cheek': '#ff4444',
    'chin': '#ff6600',
    'forehead': '#00ccff',  // Enhanced cyan color for better visibility
    'under_left_eye': '#ff00ff',
    'under_right_eye': '#ff00ff',
    'jawline_left': '#ff9600',
    'jawline_right': '#ff9600',
    'unknown_region': '#ff0000'
  };
  
  spots.forEach((spot, index) => {
    if (index < 12) { // Show first 12 spots
      const spotX = Math.min(95, Math.max(5, (spot.x / (face.width || 200)) * 100));
      const spotY = Math.min(65, Math.max(10, (spot.y / (face.height || 150)) * 60));
      const intensity = Math.min(1, Math.max(0.4, spot.contrast || 0.2));
      const confidence = spot.confidence || 0.5;
      const region = spot.facial_region || 'unknown_region';
      
      // Size based on confidence and detection count
      const spotSize = 6 + (intensity * 3) + (confidence * 2);
      const spotColor = regionColors[region] || '#ff0000';
      
      faceDisplay += `
        <div style="position: absolute; 
                    left: ${spotX}px; 
                    top: ${spotY}px; 
                    width: ${spotSize}px; 
                    height: ${spotSize}px; 
                    background: radial-gradient(circle, ${spotColor}dd 0%, ${spotColor}aa 100%); 
                    border: 1px solid ${spotColor}; 
                    border-radius: 50%;
                    box-shadow: 0 0 4px ${spotColor}aa;" 
             title="Region: ${region.replace('_', ' ')} - Spot ${index + 1} - ${Math.round(confidence * 100)}% confidence"></div>`;
    }
  });
  
  faceDisplay += `
        </div>
        
        <div style="position: absolute; bottom: 3px; left: 50%; transform: translateX(-50%); font-size: 8px; color: #dc3545; font-weight: bold; text-align: center;">
          ${spots.length} Regional Spots<br>
          <span style="opacity: 0.8;">${Object.keys(regionGroups).length} Regions</span>
        </div>
      </div>
      
      <!-- TRANSFORMATION ARROW -->
      <div style="display: flex; flex-direction: column; align-items: center; color: #667eea;">
        <div style="font-size: 20px; margin-bottom: 5px;">✨</div>
        <div style="font-size: 12px; font-weight: bold; writing-mode: vertical-rl; text-orientation: mixed;">GLAMSHADE</div>
        <div style="font-size: 20px; margin-top: 5px;">➤</div>
      </div>
      
      <!-- AFTER: Regional Concealer Treatment -->
      <div class="face-analysis-after" style="position: relative; width: 140px; height: 120px; border: 2px solid #28a745; border-radius: 12px; background: linear-gradient(145deg, #f0fff4, #e6ffe6); overflow: hidden;">
        <div style="position: absolute; top: 5px; left: 50%; transform: translateX(-50%); font-weight: bold; font-size: 10px; color: #28a745; background: white; padding: 2px 8px; border-radius: 10px;">REGIONAL TREATMENT</div>
        
        <!-- Face with region-specific concealer applied -->
        <div style="position: absolute; top: 20px; left: 15px; width: 110px; height: 80px; border: 2px solid #28a745; border-radius: 12px; background: linear-gradient(145deg, rgba(255, 228, 196, 0.9), rgba(255, 218, 185, 0.8));">
          
          <!-- Region-specific concealer coverage -->`;
  
  // Add concealer coverage for all detected spots
  spots.forEach((spot, index) => {
    if (index < 12) {
      const spotX = Math.min(95, Math.max(5, (spot.x / (face.width || 200)) * 100));
      const spotY = Math.min(65, Math.max(10, (spot.y / (face.height || 150)) * 60));
      const confidence = spot.confidence || 0.5;
      const coverageRadius = 8 + (spot.contrast || 0.2) * 4 + (confidence * 2);
      
      faceDisplay += `
        <div style="position: absolute; 
                    left: ${spotX - 2}px; 
                    top: ${spotY - 2}px; 
                    width: ${coverageRadius}px; 
                    height: ${coverageRadius}px; 
                    background: radial-gradient(circle, rgba(255, 228, 196, 0.95) 0%, rgba(240, 228, 196, 0.8) 70%, transparent 100%); 
                    border: 1px solid rgba(255, 215, 0, ${confidence * 0.5}); 
                    border-radius: 50%;
                    box-shadow: inset 0 0 3px rgba(255, 215, 0, ${confidence * 0.3});" 
             title="Regional Concealer Coverage ${index + 1}"></div>`;
    }
  });
  
  faceDisplay += `
        </div>
        
        <div style="position: absolute; bottom: 3px; left: 50%; transform: translateX(-50%); font-size: 8px; color: #28a745; font-weight: bold; text-align: center;">
          ✨ Complete Coverage<br>
          <span style="opacity: 0.8;">All Regions Treated</span>
        </div>
      </div>
    </div>
    
    <!-- Regional Analysis Summary -->
    <div style="text-align: center; margin-top: 10px; padding: 8px; background: linear-gradient(135deg, #667eea, #764ba2); color: white; border-radius: 8px; font-size: 11px;">
      <strong>🎯 Regional Face Mapping Complete</strong><br>
      <span style="opacity: 0.9;">${spots.length} spots across ${Object.keys(regionGroups).length} facial regions - ${totalDetections} total detections from ${anglesAnalyzed} angles</span>
    </div>
  `;
  
  // Add regional breakdown
  if (Object.keys(regionGroups).length > 0) {
    faceDisplay += `
      <div style="margin-top: 10px; padding: 8px; background: #f8f9fa; border-radius: 8px; font-size: 10px;">
        <strong>📍 Regional Breakdown:</strong><br>`;
    
    Object.entries(regionGroups).forEach(([region, regionSpots]) => {
      const displayRegion = region.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase());
      const regionColor = regionColors[region] || '#666';
      faceDisplay += `<span style="color: ${regionColor}; font-weight: bold;">${displayRegion}: ${regionSpots.length}</span> `;
    });
    
    faceDisplay += `</div>`;
  }
  
  return faceDisplay;
}

// Create follow-up chatbot with beauty recommendations
function createFollowUpChatbot(analysis) {
  const primaryConcealer = analysis.concealer_recommendations?.primary_concealer;
  
  return `
    <div class="beauty-chatbot" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 12px; margin-top: 20px; box-shadow: 0 4px 15px rgba(0,0,0,0.2);">
      <h4 style="margin-bottom: 15px; display: flex; align-items: center; gap: 10px;">
        <span style="font-size: 20px;">💬</span>
        <span>Glamshade Beauty Assistant</span>
      </h4>
      
      <div id="chatbot-messages" style="background: rgba(255,255,255,0.1); border-radius: 8px; padding: 15px; margin-bottom: 15px; min-height: 80px; max-height: 200px; overflow-y: auto;">
        <div class="bot-message" style="margin-bottom: 10px; padding: 8px 12px; background: rgba(255,255,255,0.2); border-radius: 15px; border-bottom-left-radius: 5px;">
          <strong>✨ Glamshade:</strong> Great analysis! I can help you find the perfect products. What would you like to do next?
        </div>
      </div>
      
      <div class="chatbot-actions" style="display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 15px;">
        <button onclick="handleChatbotAction('find_concealer')" class="chatbot-btn" style="background: #ff6b6b; color: white; border: none; padding: 8px 15px; border-radius: 20px; cursor: pointer; font-size: 12px; transition: all 0.3s;">
          🔍 Find Matching Concealer
        </button>
        <button onclick="handleChatbotAction('shop_online')" class="chatbot-btn" style="background: #4ecdc4; color: white; border: none; padding: 8px 15px; border-radius: 20px; cursor: pointer; font-size: 12px; transition: all 0.3s;">
          🛒 Shop Products Online
        </button>
        <button onclick="handleChatbotAction('application_tips')" class="chatbot-btn" style="background: #45b7d1; color: white; border: none; padding: 8px 15px; border-radius: 20px; cursor: pointer; font-size: 12px; transition: all 0.3s;">
          💄 Application Tips
        </button>
        <button onclick="handleChatbotAction('skin_care')" class="chatbot-btn" style="background: #96ceb4; color: white; border: none; padding: 8px 15px; border-radius: 20px; cursor: pointer; font-size: 12px; transition: all 0.3s;">
          🌸 Skincare Routine
        </button>
      </div>
      
      <div style="display: flex; gap: 10px; align-items: center;">
        <input type="text" id="chatbot-input" placeholder="Ask me anything about your beauty routine..." style="flex: 1; padding: 10px; border: none; border-radius: 20px; background: rgba(255,255,255,0.2); color: white; placeholder-color: rgba(255,255,255,0.7);" />
        <button onclick="sendChatbotMessage()" style="background: #ff6b6b; color: white; border: none; padding: 10px 15px; border-radius: 50%; cursor: pointer; font-size: 16px;">
          ➤
        </button>
      </div>
    </div>
  `;
}

// Initialize chatbot functionality
function initializeChatbot() {
  // Add hover effects to buttons
  document.querySelectorAll('.chatbot-btn').forEach(btn => {
    btn.addEventListener('mouseenter', function() {
      this.style.transform = 'translateY(-2px)';
      this.style.boxShadow = '0 4px 8px rgba(0,0,0,0.2)';
    });
    
    btn.addEventListener('mouseleave', function() {
      this.style.transform = 'translateY(0)';
      this.style.boxShadow = 'none';
    });
  });
  
  // Handle Enter key in input
  const input = document.getElementById('chatbot-input');
  if (input) {
    input.addEventListener('keypress', function(e) {
      if (e.key === 'Enter') {
        sendChatbotMessage();
      }
    });
  }
}

// Handle chatbot action buttons
function handleChatbotAction(action) {
  const messagesDiv = document.getElementById('chatbot-messages');
  const primaryConcealer = respDiv.querySelector('.beauty-chatbot')?.getAttribute('data-concealer') || 'Custom Match';
  
  // Add user message
  addChatMessage(getActionDisplayText(action), true);
  
  // Add bot response based on action
  setTimeout(() => {
    let botResponse = '';
    
    switch(action) {
      case 'find_concealer':
        botResponse = generateConcealerRecommendation();
        break;
      case 'shop_online':
        botResponse = generateShoppingLinks();
        break;
      case 'application_tips':
        botResponse = generateApplicationTips();
        break;
      case 'skin_care':
        botResponse = generateSkincareAdvice();
        break;
      default:
        botResponse = "I'd be happy to help! Please choose from the available options above.";
    }
    
    addChatMessage(botResponse, false);
  }, 1000);
}

// Send custom chatbot message
function sendChatbotMessage() {
  const input = document.getElementById('chatbot-input');
  const message = input.value.trim();
  
  if (message) {
    addChatMessage(message, true);
    input.value = '';
    
    // Generate AI-like response based on keywords
    setTimeout(() => {
      const response = generateAIResponse(message);
      addChatMessage(response, false);
    }, 1500);
  }
}

// Add message to chatbot
function addChatMessage(message, isUser) {
  const messagesDiv = document.getElementById('chatbot-messages');
  const messageDiv = document.createElement('div');
  
  messageDiv.style.marginBottom = '10px';
  messageDiv.style.padding = '8px 12px';
  messageDiv.style.borderRadius = '15px';
  messageDiv.style.maxWidth = '85%';
  
  if (isUser) {
    messageDiv.style.background = 'rgba(255,255,255,0.3)';
    messageDiv.style.borderBottomRightRadius = '5px';
    messageDiv.style.marginLeft = 'auto';
    messageDiv.innerHTML = `<strong>You:</strong> ${message}`;
  } else {
    messageDiv.style.background = 'rgba(255,255,255,0.2)';
    messageDiv.style.borderBottomLeftRadius = '5px';
    messageDiv.innerHTML = `<strong>✨ Glamshade:</strong> ${message}`;
  }
  
  messagesDiv.appendChild(messageDiv);
  messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

// Helper functions for bot responses
function getActionDisplayText(action) {
  const actions = {
    'find_concealer': '🔍 Find Matching Concealer',
    'shop_online': '🛒 Shop Products Online',
    'application_tips': '💄 Application Tips',
    'skin_care': '🌸 Skincare Routine'
  };
  return actions[action] || action;
}

function generateConcealerRecommendation() {
  return `Based on your skin analysis, I recommend these concealer matches:<br><br>
    🎨 <strong>Top Pick:</strong> NARS Radiant Creamy Concealer - Perfect for your skin tone<br>
    💄 <strong>Budget Option:</strong> Maybelline Fit Me Concealer<br>
    ✨ <strong>Luxury Choice:</strong> Fenty Beauty Pro Filt'r Concealer<br><br>
    Would you like specific shade recommendations or shopping links?`;
}

function generateShoppingLinks() {
  return `🛒 Here are the best places to shop for your recommended products:<br><br>
    <a href="https://www.sephora.com/search?keyword=concealer" target="_blank" style="color: #ffeb3b;">🔸 Sephora - Premium Selection</a><br>
    <a href="https://www.ulta.com/shop/makeup/face/concealer" target="_blank" style="color: #ffeb3b;">🔸 Ulta Beauty - Wide Range</a><br>
    <a href="https://www.amazon.com/s?k=face+concealer" target="_blank" style="color: #ffeb3b;">🔸 Amazon - Convenient Delivery</a><br>
    <a href="https://www.target.com/c/concealer-makeup-beauty/-/N-4ykbi" target="_blank" style="color: #ffeb3b;">🔸 Target - Affordable Options</a><br><br>
    💡 Pro tip: Always check reviews and return policies before purchasing!`;
}

function generateApplicationTips() {
  return `💄 Expert Application Tips for Perfect Coverage:<br><br>
    ✅ <strong>Prep:</strong> Always moisturize first for smooth application<br>
    ✅ <strong>Color Correct:</strong> Use orange/red corrector for dark spots first<br>
    ✅ <strong>Apply:</strong> Pat concealer with fingertip or small brush<br>
    ✅ <strong>Blend:</strong> Gentle pressing motions, never rub<br>
    ✅ <strong>Set:</strong> Light dusting of translucent powder<br>
    ✅ <strong>Build:</strong> Apply thin layers for natural finish<br><br>
    🎯 Remember: Less is more for a natural, skin-like finish!`;
}

function generateSkincareAdvice() {
  return `🌸 Skincare Routine to Minimize Dark Spots:<br><br>
    🌅 <strong>Morning:</strong><br>
    • Gentle cleanser → Vitamin C serum → Moisturizer → SPF 30+<br><br>
    🌙 <strong>Evening:</strong><br>
    • Double cleanse → Retinol/AHA (alternate nights) → Hydrating serum → Night moisturizer<br><br>
    🎯 <strong>Spot Treatment:</strong><br>
    • Niacinamide serum for dark spots<br>
    • Hydrocolloid patches for active breakouts<br><br>
    ⚡ Results typically visible in 6-8 weeks with consistent use!`;
}

function generateAIResponse(message) {
  const lowerMessage = message.toLowerCase();
  
  if (lowerMessage.includes('concealer') || lowerMessage.includes('coverage')) {
    return "For concealer recommendations, I suggest looking for one that's one shade lighter than your skin tone. The key is finding the right undertone match!";
  } else if (lowerMessage.includes('price') || lowerMessage.includes('budget')) {
    return "Great question! Drugstore options like Maybelline Fit Me (£6-8) work wonderfully, while premium choices like NARS (£25-30) offer longer wear. Your budget, your choice! 💫";
  } else if (lowerMessage.includes('shade') || lowerMessage.includes('color')) {
    return "Based on your skin analysis, look for warm/neutral undertones. I'd be happy to help you find specific shade matches at different retailers!";
  } else if (lowerMessage.includes('application') || lowerMessage.includes('how')) {
    return "The secret is in the technique! Use a small brush or your fingertip, pat gently, and build coverage gradually. Would you like a step-by-step tutorial?";
  } else {
    return "That's a great question! I'm here to help with all your beauty needs. Feel free to ask about products, application techniques, or skincare routines! ✨";
  }
}

// Draw aggregated spots on the canvas
function drawAggregatedSpots(spots) {
  if (!spots || spots.length === 0) return;
  
  ctx.clearRect(0, 0, overlay.width, overlay.height);
  
  spots.forEach((spot, index) => {
    // Color based on confidence
    const confidence = spot.confidence_score || 0.5;
    const alpha = 0.3 + (confidence * 0.4); // Range: 0.3 to 0.7
    
    // Size based on severity
    const severity = spot.severity || 0.5;
    const borderWidth = 1 + (severity * 3); // Range: 1 to 4
    
    // Draw spot
    ctx.strokeStyle = `rgba(255, 0, 0, ${alpha + 0.3})`;
    ctx.fillStyle = `rgba(255, 0, 0, ${alpha})`;
    ctx.lineWidth = borderWidth;
    
    ctx.beginPath();
    ctx.rect(spot.x, spot.y, spot.width, spot.height);
    ctx.fill();
    ctx.stroke();
    
    // Add confidence indicator
    ctx.fillStyle = `rgba(255, 255, 255, 0.8)`;
    ctx.font = "12px Arial";
    ctx.fillText(`${Math.round(confidence * 100)}%`, spot.x + 2, spot.y + 15);
  });
}

sendBtn.addEventListener("click", async () => {
  const command = cmdInput.value.trim();
  if (!command) return;
  respDiv.textContent = "...processing...";
  const res = await fetch("/api/assistant", {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({command})
  });
  const data = await res.json();
  respDiv.textContent = data.response || "No response";
  cmdInput.value = "";

  if (data.action === "analyze_face") {
    setTimeout(() => analyzeFace(), 1000);
  }
});

cmdInput.addEventListener("keypress", (e) => {
  if (e.key === "Enter") {
    sendBtn.click();
  }
});

analyzeBtn.addEventListener("click", analyzeFace);
multiAngleBtn.addEventListener("click", startMultiAngleCapture);
document.getElementById("track-btn").addEventListener("click", startRealTimeTracking);
clearBtn.addEventListener("click", clearAnalysis);

// Multi-angle capture functionality
async function startMultiAngleCapture() {
  if (isMultiAngleCapture) return;
  
  try {
    const response = await fetch('/api/start_multi_angle_capture', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({})
    });
    
    const result = await response.json();
    
    if (result.success) {
      isMultiAngleCapture = true;
      multiAngleSession = {
        current_angle: result.current_angle,
        progress: result.progress
      };
      
      showMultiAngleModal(result);
    } else {
      respDiv.innerHTML = `<div style="color: red;">Failed to start multi-angle capture: ${result.error}</div>`;
    }
  } catch (error) {
    respDiv.innerHTML = `<div style="color: red;">Error starting multi-angle capture: ${error.message}</div>`;
  }
}

function showMultiAngleModal(sessionData) {
  const section = document.getElementById('multi-angle-section');
  const progressFill = document.getElementById('progress-fill');
  const progressText = document.getElementById('progress-text');
  const instructionTitle = document.getElementById('instruction-title');
  const instructionText = document.getElementById('instruction-text');
  const instructionTips = document.getElementById('instruction-tips');
  const captureBtn = document.getElementById('capture-angle-btn');
  
  // Update modal content
  progressText.textContent = sessionData.progress;
  progressFill.style.width = '0%';
  
  if (sessionData.angle_instructions) {
    const instructions = sessionData.angle_instructions;
    instructionTitle.textContent = instructions.title;
    instructionText.textContent = instructions.instruction;
    
    instructionTips.innerHTML = '';
    instructions.tips.forEach(tip => {
      const li = document.createElement('li');
      li.textContent = tip;
      instructionTips.appendChild(li);
    });
  }
  
  captureBtn.textContent = 'Capture This Angle';
  captureBtn.disabled = false;
  
  section.style.display = 'block';
}

async function captureCurrentAngle() {
  if (!isMultiAngleCapture || !multiAngleSession) return;
  
  const captureBtn = document.getElementById('capture-angle-btn');
  captureBtn.disabled = true;
  captureBtn.textContent = 'Capturing...';
  
  try {
    const imageData = await captureImage();
    
    const response = await fetch('/api/capture_angle', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ image: imageData })
    });
    
    const result = await response.json();
    
    if (result.success) {
      // Update progress
      const progressFill = document.getElementById('progress-fill');
      const progressText = document.getElementById('progress-text');
      const completed = parseInt(result.progress.split('/')[0]);
      const progress = (completed / 5) * 100;
      
      progressFill.style.width = `${progress}%`;
      progressText.textContent = result.progress;
      
      if (result.completed) {
        // Session complete
        completeMultiAngleSession(result);
      } else {
        // Move to next angle
        updateAngleInstructions(result);
        captureBtn.textContent = 'Capture This Angle';
        captureBtn.disabled = false;
      }
    } else {
      if (result.retry) {
        // Allow retry for this angle
        captureBtn.textContent = 'Retry Capture';
        captureBtn.disabled = false;
        
        const instructionText = document.getElementById('instruction-text');
        instructionText.innerHTML = `<span style="color: #e74c3c;">${result.error}</span>`;
      } else {
        throw new Error(result.error);
      }
    }
  } catch (error) {
    captureBtn.textContent = 'Error - Retry';
    captureBtn.disabled = false;
    respDiv.innerHTML = `<div style="color: red;">Capture failed: ${error.message}</div>`;
  }
}

function updateAngleInstructions(result) {
  const instructionTitle = document.getElementById('instruction-title');
  const instructionText = document.getElementById('instruction-text');
  const instructionTips = document.getElementById('instruction-tips');
  
  if (result.angle_instructions) {
    const instructions = result.angle_instructions;
    instructionTitle.textContent = instructions.title;
    instructionText.textContent = instructions.instruction;
    
    instructionTips.innerHTML = '';
    instructions.tips.forEach(tip => {
      const li = document.createElement('li');
      li.textContent = tip;
      instructionTips.appendChild(li);
    });
  }
  
  multiAngleSession.current_angle = result.next_angle;
  multiAngleSession.progress = result.progress;
}

function completeMultiAngleSession(result) {
  const section = document.getElementById('multi-angle-section');
  const sectionBody = document.querySelector('.section-body');
  
  sectionBody.innerHTML = `
    <div class="completion-message" style="text-align: center; padding: 20px;">
      <h3 style="color: #28a745; margin-bottom: 15px;">✅ Multi-Angle Dark Spot Analysis Complete!</h3>
      <p style="margin-bottom: 20px;">All 5 angles have been captured and analyzed for dark spots.</p>
      <div class="completion-actions">
        <button id="view-results-btn" class="capture-btn" style="margin-right: 10px;">View Dark Spot Results</button>
        <button id="close-complete-btn" class="cancel-btn">Close</button>
      </div>
    </div>
  `;
  
  document.getElementById('view-results-btn').addEventListener('click', () => {
    displayMultiAngleResults(result.aggregated_analysis);
    closeMultiAngleModal();
  });
  
  document.getElementById('close-complete-btn').addEventListener('click', closeMultiAngleModal);
  
  isMultiAngleCapture = false;
  multiAngleSession = null;
}

function displayMultiAngleResults(aggregatedAnalysis) {
  if (!aggregatedAnalysis) {
    respDiv.innerHTML = '<div style="color: red;">No dark spot analysis data available</div>';
    return;
  }
  
  let resultHtml = `
    <div class="multi-angle-results">
      <h2 style="color: #17a2b8; margin-bottom: 15px;">🎯 Multi-Angle Dark Spot Analysis</h2>
      
      <div class="spot-statistics" style="background: linear-gradient(135deg, #f8f9fa, #e9ecef); padding: 15px; border-radius: 8px; margin-bottom: 15px;">
        <h3>📊 Dark Spot Summary</h3>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
          <div><strong>Best Angle:</strong> ${aggregatedAnalysis.overall_statistics?.best_angle || 'N/A'}</div>
          <div><strong>Most Spots Detected:</strong> ${aggregatedAnalysis.overall_statistics?.worst_angle || 'N/A'}</div>
          <div><strong>Average Contrast:</strong> ${aggregatedAnalysis.overall_statistics?.average_quality?.toFixed(1) || 'N/A'}%</div>
          <div><strong>Spot Visibility Range:</strong> ${aggregatedAnalysis.overall_statistics?.quality_range?.toFixed(1) || 'N/A'} points</div>
        </div>
      </div>
      
      <div class="spot-regional-breakdown">
        <h3>🎯 Dark Spots by Facial Region</h3>
  `;
  
  if (aggregatedAnalysis.regional_aggregation) {
    Object.entries(aggregatedAnalysis.regional_aggregation).forEach(([region, data]) => {
      const regionName = region.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase());
      const avgContrast = data.average_quality?.toFixed(1) || 'N/A';
      const spotVariation = data.quality_range?.toFixed(1) || 'N/A';
      const consistency = data.consistency_score?.toFixed(1) || 'N/A';
      
      let contrastColor = '#44aa44';
      if (parseFloat(avgContrast) >= 60) contrastColor = '#ff4444';
      else if (parseFloat(avgContrast) >= 40) contrastColor = '#dd8844';
      else if (parseFloat(avgContrast) >= 20) contrastColor = '#dddd44';
      
      resultHtml += `
        <div class="region-analysis" style="border-left: 4px solid ${contrastColor}; padding: 10px; margin: 10px 0; background: #fff; border-radius: 4px;">
          <h4 style="margin: 0 0 8px 0; color: ${contrastColor};">${regionName}</h4>
          <div style="font-size: 0.9em; color: #666;">
            <strong>Average Dark Spot Contrast:</strong> ${avgContrast}% | 
            <strong>Spot Variation:</strong> ${spotVariation} points | 
            <strong>Consistency:</strong> ${consistency}%<br>
            <strong>Clearest in:</strong> ${data.best_angle} angle | 
            <strong>Most visible in:</strong> ${data.worst_angle} angle
          </div>
        </div>
      `;
    });
  }
  
  resultHtml += `
      </div>
      
      <div class="concealer-recommendations" style="background: #f0f8e8; padding: 15px; border-radius: 8px; margin-top: 15px;">
        <h3>� Personalized Concealer Recommendations</h3>
        <p style="margin-bottom: 10px;">Based on your multi-angle dark spot analysis:</p>
  `;
  
  // Add concealer recommendations if available
  if (aggregatedAnalysis.concealer_recommendations) {
    aggregatedAnalysis.concealer_recommendations.forEach(concealer => {
      resultHtml += `
        <div class="concealer-item" style="background: white; padding: 12px; margin: 8px 0; border-radius: 6px; border-left: 4px solid #28a745;">
          <div style="display: flex; align-items: center; gap: 8px;">
            <span style="display: inline-block; width: 20px; height: 20px; background-color: ${concealer.hex || '#ffffff'}; border: 1px solid #ccc; border-radius: 50%;"></span>
            <strong>${concealer.brand || 'Unknown'} - ${concealer.shade || 'Unknown'}</strong>
          </div>
          <div style="font-size: 0.9em; color: #666; margin-top: 5px;">
            ${concealer.application_tip || 'Apply with gentle dabbing motions for best coverage'}
          </div>
        </div>
      `;
    });
  } else {
    resultHtml += '<p style="color: #666;">No specific concealer recommendations available for this analysis.</p>';
  }
  
  resultHtml += `
      </div>
    </div>
  `;
  
  respDiv.innerHTML = resultHtml;
}

function closeMultiAngleModal() {
  const section = document.getElementById('multi-angle-section');
  section.style.display = 'none';
  isMultiAngleCapture = false;
  multiAngleSession = null;
}

// Event listeners for multi-angle section
document.getElementById('capture-angle-btn').addEventListener('click', captureCurrentAngle);
document.getElementById('cancel-capture-btn').addEventListener('click', closeMultiAngleModal);
document.getElementById('close-section').addEventListener('click', closeMultiAngleModal);

startCamera();
