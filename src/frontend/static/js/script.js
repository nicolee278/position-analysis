// Global JavaScript functions for the Echo Analysis Platform

// Initialize all components when DOM is fully loaded
document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    initializeTooltips();
    
    // Initialize popovers
    initializePopovers();
    
    // Initialize chart controls
    initializeChartControls();
    
    // Initialize network controls
    initializeNetworkControls();
    
    // Handle responsive behavior
    handleResponsive();
    
    // Set up event listeners
    setupEventListeners();
});

// Initialize Bootstrap tooltips
function initializeTooltips() {
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
}

// Initialize Bootstrap popovers
function initializePopovers() {
    var popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    var popoverList = popoverTriggerList.map(function(popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });
}

// Initialize chart controls
function initializeChartControls() {
    var chartControlButtons = document.querySelectorAll('.chart-controls .btn');
    chartControlButtons.forEach(function(button) {
        button.addEventListener('click', function() {
            // Remove active class from all buttons
            chartControlButtons.forEach(function(btn) {
                btn.classList.remove('active');
                btn.classList.add('btn-outline-secondary');
                btn.classList.remove('btn-secondary');
            });
            
            // Add active class to clicked button
            this.classList.add('active');
            this.classList.remove('btn-outline-secondary');
            this.classList.add('btn-secondary');
            
            // Trigger chart update based on selected time range
            updateChartTimeRange(this.textContent.trim());
        });
    });
}

// Initialize network controls
function initializeNetworkControls() {
    var networkControlButtons = document.querySelectorAll('.network-controls .btn');
    networkControlButtons.forEach(function(button) {
        button.addEventListener('click', function() {
            var action = this.textContent.trim();
            handleNetworkAction(action);
        });
    });
}

// Handle network visualization actions
function handleNetworkAction(action) {
    // This function would be connected to the actual network visualization library
    // For now, we'll just log the action
    console.log('Network action:', action);
    
    // Example: Show loading state
    var networkGraph = document.getElementById('networkGraph');
    if (networkGraph) {
        // Add loading indicator if needed
    }
}

// Update chart time range
function updateChartTimeRange(timeRange) {
    // This function would be connected to the actual chart library
    // For now, we'll just log the selected time range
    console.log('Updating chart time range:', timeRange);
    
    // Example: Show loading state for the chart
    var charts = document.querySelectorAll('.echarts-for-react');
    charts.forEach(function(chart) {
        // Add loading indicator if needed
    });
}

// Handle responsive behavior
function handleResponsive() {
    // Update chart sizes on window resize
    window.addEventListener('resize', function() {
        // This would trigger chart resize for all ECharts instances
        window.echartsInstances = window.echartsInstances || [];
        window.echartsInstances.forEach(function(chart) {
            chart.resize();
        });
    });
    
    // Check current viewport and adjust layout if needed
    checkViewportSize();
}

// Check viewport size and adjust layout
function checkViewportSize() {
    var viewportWidth = window.innerWidth;
    
    if (viewportWidth < 768) {
        // Mobile view adjustments
        document.body.classList.add('mobile-view');
        document.body.classList.remove('desktop-view');
    } else {
        // Desktop view adjustments
        document.body.classList.add('desktop-view');
        document.body.classList.remove('mobile-view');
    }
}

// Set up event listeners for various components
function setupEventListeners() {
    // Handle analysis tool buttons
    handleAnalysisTools();
    
    // Handle event list items
    handleEventListItems();
    
    // Handle user profile interactions
    handleUserProfileInteractions();
}

// Handle analysis tool buttons
function handleAnalysisTools() {
    var analysisButtons = document.querySelectorAll('.card-body .btn-primary');
    analysisButtons.forEach(function(button) {
        button.addEventListener('click', function() {
            var toolName = this.closest('.card-body').querySelector('.card-title').textContent;
            
            // Show loading state
            this.innerHTML = '<i class="fa fa-spinner fa-spin"></i> 处理中...';
            this.disabled = true;
            
            // Simulate analysis process
            setTimeout(function() {
                button.innerHTML = '分析完成';
                button.classList.remove('btn-primary');
                button.classList.add('btn-success');
                
                // Reset button after 3 seconds
                setTimeout(function() {
                    button.innerHTML = '分析';
                    button.classList.remove('btn-success');
                    button.classList.add('btn-primary');
                    button.disabled = false;
                }, 3000);
            }, 2000);
        });
    });
}

// Handle event list items
function handleEventListItems() {
    var eventItems = document.querySelectorAll('.event-item');
    eventItems.forEach(function(item) {
        item.addEventListener('click', function() {
            // Remove active class from all items
            eventItems.forEach(function(evItem) {
                evItem.classList.remove('bg-light');
            });
            
            // Add active class to clicked item
            this.classList.add('bg-light');
            
            // Get event details
            var eventTitle = this.querySelector('.event-title').textContent;
            console.log('Selected event:', eventTitle);
        });
    });
}

// Handle user profile interactions
function handleUserProfileInteractions() {
    var userProfileItems = document.querySelectorAll('.list-group-item');
    userProfileItems.forEach(function(item) {
        item.addEventListener('click', function() {
            console.log('Selected user profile item:', this.textContent.trim());
        });
    });
}

// Utility function to format numbers with commas
function formatNumberWithCommas(x) {
    return x.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

// Utility function to format percentages
function formatPercentage(value, decimals) {
    return (value * 100).toFixed(decimals) + '%';
}

// Utility function to get random color
function getRandomColor() {
    var letters = '0123456789ABCDEF';
    var color = '#';
    for (var i = 0; i < 6; i++) {
        color += letters[Math.floor(Math.random() * 16)];
    }
    return color;
}

// Utility function to show notification
function showNotification(message, type) {
    // Create notification element
    var notification = document.createElement('div');
    notification.className = 'notification ' + type;
    notification.innerHTML = message;
    
    // Add to body
    document.body.appendChild(notification);
    
    // Show notification
    setTimeout(function() {
        notification.classList.add('show');
    }, 10);
    
    // Hide notification after 3 seconds
    setTimeout(function() {
        notification.classList.remove('show');
        setTimeout(function() {
            notification.remove();
        }, 300);
    }, 3000);
}

// Store ECharts instances for easy access
window.echartsInstances = window.echartsInstances || [];

// Function to register ECharts instance
function registerEChartsInstance(instance) {
    window.echartsInstances.push(instance);
}